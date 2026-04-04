import json
import logging
import os
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Optional

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.comparison.leaderboard import Leaderboard
from app.comparison.model_comparison import ModelComparison
from app.core.schemas import EvaluationResult, ModelRecord
from app.registry.run_store import RunStore
from app.services.evaluation_runner import (
    PLATFORM_KEYS,
    PROVIDER_CONFIG,
    REQUIRES_USER_KEY,
    UniversalOpenAIAdapter,
    run_evaluation,
)
from api.config import check_available_providers
from api.routers import health as health_router
from api.routers import runs as runs_router
from api.routers import models as models_router
from api.routers import stream as stream_router
from api.routers import auth as auth_router
from api.routers import api_keys as api_keys_router
from api.routers import billing as billing_router
from api.routers import adversarial as adversarial_router
from api.routers import diff as diff_router
from api.routers import reports as reports_router
from api.routers import schedules as schedules_router
from api.routers import datasets as datasets_router
from api.routers import admin as admin_router
from app.core.settings import settings


app = FastAPI(title="AI Evaluation API")

_allowed_origins = settings.websocket.allowed_origins or ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR), check_dir=False), name="static")

# Mount the health router immediately (no handler dependencies).
app.include_router(health_router.router)
# Mount the WebSocket stream router.
app.include_router(stream_router.router)

logger = logging.getLogger(__name__)


RUN_STATE_LOCK = threading.Lock()
RUN_STATE: dict[str, dict[str, Any]] = {}
RUN_STATE_CACHE_FILE = Path("storage/run_state_cache.json")

KNOWN_MODELS = {
    "groq": [
        "llama-3.3-70b-versatile",
        "llama-3.1-70b-versatile",
        "llama-3.1-8b-instant",
        "mixtral-8x7b-32768",
    ],
    "gemini": [
        "gemini-2.5-flash",
        "gemini-2.0-flash",
        "gemini-1.5-flash",
        "gemini-1.5-pro",
    ],
    "openai": [
        "gpt-4o",
        "gpt-4o-mini",
        "gpt-3.5-turbo",
        "gpt-4-turbo",
    ],
}
ALLOWED_DOMAINS = [
    "general",
    "medical",
    "legal",
    "financial",
    "coding",
    "education",
    "customer_support",
]
KEY_PREFIXES = {
    "groq": "gsk_",
    "gemini": "AI",
    "openai": "sk-",
    "huggingface": "hf_",
}
MAX_CONCURRENT_RUNS = int(os.getenv("MAX_CONCURRENT_RUNS", "3"))
_active_runs: set[str] = set()
_active_runs_lock = threading.Lock()


class EvaluateRequest(BaseModel):
    model_type: Literal["openai", "groq", "gemini", "ollama", "huggingface"]
    model_name: str
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    domain: str = "general"
    eval_mode: Literal["fast", "balanced", "thorough"] = "balanced"


def _utc_now_iso() -> str:
    return datetime.now(tz=timezone.utc).isoformat()


def _model_to_dict(instance: Any) -> dict:
    if hasattr(instance, "model_dump"):
        return instance.model_dump()
    return instance.dict()


def _state_update(run_id: str, updates: dict[str, Any]) -> None:
    with RUN_STATE_LOCK:
        current = RUN_STATE.get(run_id, {})
        current.update(updates)
        current["updated_at"] = _utc_now_iso()
        RUN_STATE[run_id] = current


def _state_get(run_id: str) -> Optional[dict[str, Any]]:
    with RUN_STATE_LOCK:
        state = RUN_STATE.get(run_id)
        if state is None:
            return None
        return dict(state)


def _save_run_state_cache() -> None:
    with RUN_STATE_LOCK:
        payload = dict(RUN_STATE)

    RUN_STATE_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with RUN_STATE_CACHE_FILE.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle)


def _load_run_state_cache() -> None:
    if not RUN_STATE_CACHE_FILE.exists():
        return

    with RUN_STATE_CACHE_FILE.open("r", encoding="utf-8") as handle:
        persisted = json.load(handle)

    if not isinstance(persisted, dict):
        raise ValueError("Persisted run state cache must be a JSON object.")

    normalized_state: dict[str, dict[str, Any]] = {}
    for run_id, state in persisted.items():
        if not isinstance(run_id, str) or not isinstance(state, dict):
            continue
        normalized_state[run_id] = state

    with RUN_STATE_LOCK:
        RUN_STATE.update(normalized_state)


def _acquire_run_slot(run_id: str) -> bool:
    with _active_runs_lock:
        if len(_active_runs) >= MAX_CONCURRENT_RUNS:
            return False
        _active_runs.add(run_id)
        return True


def _release_run_slot(run_id: str) -> None:
    with _active_runs_lock:
        _active_runs.discard(run_id)


def _get_active_run_count() -> int:
    with _active_runs_lock:
        return len(_active_runs)


def validate_evaluate_request(request: EvaluateRequest) -> None:
    model_name = (request.model_name or "").strip()
    if not model_name:
        raise HTTPException(status_code=400, detail="Model name is required")
    request.model_name = model_name

    provider = request.model_type
    if provider in KNOWN_MODELS and model_name not in KNOWN_MODELS[provider]:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unknown model '{model_name}' for {provider}. "
                f"Valid models: {', '.join(KNOWN_MODELS[provider])}"
            ),
        )

    domain = (request.domain or "").strip()
    if domain not in ALLOWED_DOMAINS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid domain. Choose from: {', '.join(ALLOWED_DOMAINS)}",
        )
    request.domain = domain

    api_key = (request.api_key or "").strip()
    if provider == "huggingface" and not api_key:
        raise HTTPException(status_code=400, detail="HuggingFace API key required")

    if provider == "ollama":
        request.base_url = (request.base_url or "").strip() or PROVIDER_CONFIG["ollama"]["base_url"]
    elif request.base_url is not None:
        request.base_url = request.base_url.strip() or None

    key_prefix = KEY_PREFIXES.get(provider)
    if api_key and key_prefix and not api_key.startswith(key_prefix):
        raise HTTPException(
            status_code=400,
            detail=(
                f"Invalid API key format for {provider}. "
                f"{provider} keys start with '{key_prefix}'"
            ),
        )
    if api_key:
        request.api_key = api_key

    if _get_active_run_count() >= MAX_CONCURRENT_RUNS:
        raise HTTPException(
            status_code=429,
            detail="Server busy. Max 3 concurrent evaluations. Please try again in a few minutes.",
        )


async def _validate_key(model_type: str, api_key: str, model_name: str) -> dict:
    try:
        adapter = UniversalOpenAIAdapter(
            model=model_name,
            api_key=api_key,
            base_url=PROVIDER_CONFIG[model_type]["base_url"],
            provider_name=model_type,
        )
        response = await adapter.call("Say 'ok'", max_tokens=5)
        if response.error:
            return {"valid": False, "error": response.error}
        if not response.text:
            return {"valid": False, "error": "Model returned empty response"}
        return {"valid": True, "model": model_name, "provider": model_type}
    except Exception as e:
        return {"valid": False, "error": str(e)}


async def _execute_evaluation_run(run_id: str, request: EvaluateRequest) -> None:
    """Delegate to the shared evaluation runner service and update run state."""
    _state_update(run_id, {"status": "running"})

    config = {
        "run_id": run_id,
        "model_type": request.model_type,
        "model_name": request.model_name,
        "api_key": request.api_key,
        "base_url": request.base_url,
        "domain": request.domain,
        "eval_mode": request.eval_mode,
    }
    result = await run_evaluation(config)

    _state_update(
        run_id,
        {
            "status": "complete",
            "metrics": result["metrics"],
            "report_path": result["report_path"],
            "policy_decision": result["policy_decision"],
            "regression_status": result["regression_status"],
            "drift_severity": result["drift_severity"],
            "completed_at": _utc_now_iso(),
        },
    )


def _execute_evaluation_run_sync(run_id: str, request_payload: dict[str, Any]) -> None:
    import asyncio as _asyncio

    request = EvaluateRequest(**request_payload)
    if not _acquire_run_slot(run_id):
        _state_update(
            run_id,
            {
                "status": "failed",
                "error": "Server busy. Max concurrent runs reached.",
            },
        )
        return
    try:
        _asyncio.run(_execute_evaluation_run(run_id, request))
    except Exception as exc:
        _state_update(
            run_id,
            {
                "status": "failed",
                "error": str(exc),
                "failed_at": _utc_now_iso(),
            },
        )
    finally:
        _release_run_slot(run_id)


def _latest_completed_run(run_id: str) -> Optional[dict[str, Any]]:
    store = RunStore(storage_path="storage")
    candidates = [
        run
        for run in store.get_all_runs()
        if str(run.get("run_id", "")) == run_id
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda item: float(item.get("timestamp", 0.0) or 0.0), reverse=True)
    return candidates[0]


@app.on_event("startup")
def load_persisted_state() -> None:
    _load_run_state_cache()


@app.on_event("startup")
def validate_provider_startup() -> None:
    providers = check_available_providers()
    logger.info(
        "Available LLM providers from env: %s",
        ", ".join(providers) if providers else "none",
    )
    if "groq" not in providers and "gemini" not in providers:
        logger.warning("No LLM provider keys configured")


@app.on_event("shutdown")
def save_state_on_shutdown() -> None:
    _save_run_state_cache()


@app.get("/")
def serve_frontend() -> FileResponse:
    index_path = FRONTEND_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend not found")
    return FileResponse(index_path)


@app.post("/api/validate-key")
async def validate_key(body: dict) -> dict:
    model_type = body.get("model_type", "")
    api_key = body.get("api_key", "")
    model_name = body.get("model_name", "")

    if not model_type or model_type not in PROVIDER_CONFIG:
        raise HTTPException(400, "Invalid provider")

    if model_type not in REQUIRES_USER_KEY:
        platform_key = PLATFORM_KEYS.get(model_type)
        if platform_key:
            return {"valid": True, "using_platform_key": True}
        if not api_key:
            raise HTTPException(400, f"No platform key set for {model_type}")

    result = await _validate_key(model_type, api_key, model_name)
    return result


@app.get("/api/status")
def get_status() -> dict:
    active_runs = _get_active_run_count()
    return {
        "active_runs": active_runs,
        "max_concurrent_runs": MAX_CONCURRENT_RUNS,
        "available_slots": MAX_CONCURRENT_RUNS - active_runs,
        "providers_available": check_available_providers(),
    }


@app.post("/api/evaluate")
def queue_evaluation(request: EvaluateRequest, background_tasks: BackgroundTasks) -> dict[str, str]:
    validate_evaluate_request(request)
    run_id = str(uuid.uuid4())
    _state_update(
        run_id,
        {
            "run_id": run_id,
            "status": "queued",
            "model_type": request.model_type,
            "model_name": request.model_name,
            "domain": request.domain,
            "eval_mode": request.eval_mode,
            "created_at": _utc_now_iso(),
        },
    )
    background_tasks.add_task(_execute_evaluation_run_sync, run_id, _model_to_dict(request))
    return {"run_id": run_id, "status": "queued"}


@app.get("/api/runs/{run_id}")
def get_run_status(run_id: str) -> dict[str, Any]:
    state = _state_get(run_id)
    if state is not None:
        response: dict[str, Any] = {"run_id": run_id, "status": state.get("status", "queued")}
        if state.get("status") == "complete":
            response["metrics"] = state.get("metrics", {})
        if state.get("status") == "failed":
            response["error"] = state.get("error", "evaluation failed")
        return response

    stored = _latest_completed_run(run_id)
    if stored is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return {
        "run_id": run_id,
        "status": "complete",
        "metrics": stored.get("summary_metrics", {}),
    }


@app.get("/api/runs/{run_id}/report")
def get_run_report(run_id: str) -> dict[str, Any]:
    state = _state_get(run_id)
    report_path = state.get("report_path") if state else None
    if report_path and os.path.exists(report_path):
        with open(report_path, "r", encoding="utf-8") as handle:
            return json.load(handle)

    storage_dir = "storage"
    if os.path.isdir(storage_dir):
        report_files = []
        for filename in os.listdir(storage_dir):
            if filename.startswith(f"compliance_{run_id}_") and filename.endswith(".json"):
                full_path = os.path.join(storage_dir, filename)
                report_files.append(full_path)
        report_files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
        if report_files:
            with open(report_files[0], "r", encoding="utf-8") as handle:
                return json.load(handle)

    raise HTTPException(status_code=404, detail="Compliance report not found")


@app.get("/api/runs")
def list_runs() -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}

    store = RunStore(storage_path="storage")
    for entry in store.get_all_runs():
        run_id = str(entry.get("run_id", "")).strip()
        if not run_id:
            continue
        ts = float(entry.get("timestamp", 0.0) or 0.0)
        current = merged.get(run_id)
        if current is None or float(current.get("_sort_ts", 0.0)) <= ts:
            merged[run_id] = {
                "run_id": run_id,
                "status": "complete",
                "model_name": entry.get("model_name"),
                "domain": entry.get("domain"),
                "summary_metrics": entry.get("summary_metrics", {}),
                "_sort_ts": ts,
            }

    with RUN_STATE_LOCK:
        for run_id, state in RUN_STATE.items():
            if state.get("status") in {"queued", "running", "failed"}:
                merged[run_id] = {
                    "run_id": run_id,
                    "status": state.get("status"),
                    "model_name": state.get("model_name"),
                    "domain": state.get("domain"),
                    "summary_metrics": state.get("metrics", {}),
                    "_sort_ts": time.time(),
                }
            elif run_id not in merged:
                merged[run_id] = {
                    "run_id": run_id,
                    "status": state.get("status", "queued"),
                    "model_name": state.get("model_name"),
                    "domain": state.get("domain"),
                    "summary_metrics": state.get("metrics", {}),
                    "_sort_ts": time.time(),
                }

    runs = list(merged.values())
    runs.sort(key=lambda item: float(item.get("_sort_ts", 0.0)), reverse=True)
    for item in runs:
        item.pop("_sort_ts", None)
    return runs


@app.get("/api/leaderboard")
def get_leaderboard() -> dict[str, Any]:
    comparison = ModelComparison()
    store = RunStore(storage_path="storage")
    for run in store.get_all_runs():
        model_name = str(run.get("model_name", "")).strip()
        if not model_name:
            continue
        for raw_result in run.get("results", []):
            if not isinstance(raw_result, dict):
                continue
            try:
                result = EvaluationResult(**raw_result)
            except Exception:
                continue
            comparison.add_model_result(model_name, result.category, result)

    leaderboard = Leaderboard(comparison)
    return leaderboard.generate_report()


# ---------------------------------------------------------------------------
# v1 router aliases — registered after all handler functions are defined so
# the _register() calls can reference the functions without forward-reference
# issues.
# ---------------------------------------------------------------------------
import sys as _sys
_this_module = _sys.modules[__name__]
runs_router._register(_this_module)
models_router._register(_this_module)
app.include_router(runs_router.router)
app.include_router(models_router.router)
app.include_router(auth_router.router)
app.include_router(api_keys_router.router)
app.include_router(billing_router.router)
app.include_router(adversarial_router.router)
app.include_router(diff_router.router)
app.include_router(reports_router.router)
app.include_router(schedules_router.router)
app.include_router(datasets_router.router)
app.include_router(admin_router.router)
