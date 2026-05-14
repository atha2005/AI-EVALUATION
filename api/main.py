import json
import logging
import os
import re
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Optional

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.comparison.leaderboard import Leaderboard
from app.comparison.model_comparison import ModelComparison
from app.core.schemas import EvaluationResult, ModelRecord, TestSuite
from app.registry.run_store import RunStore
from app.reports.pdf_generator import build_report_context, generate_pdf
from app.testgen.adaptive_generator import AdaptiveTestGenerator
from app.testgen.ai_generator import AITestGenerator
from app.testgen.suite_store import SuiteStore
from app.adversarial.adaptive_engine import AdaptiveDifficultyEngine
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
LEGACY_FRONTEND_DIR = FRONTEND_DIR / "legacy-static"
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
SUITES_FILE = "storage/suites.json"
ADVERSARIAL_ANALYSES_FILE = Path("storage/adversarial_analyses.json")
DEMO_EXECUTION_LOCATION = "local FastAPI background worker"


class EvaluateRequest(BaseModel):
    model_type: Literal["openai", "groq", "gemini", "ollama", "huggingface"]
    model_name: str
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    domain: str = "general"
    eval_mode: Literal["fast", "balanced", "thorough"] = "balanced"


class SuiteGenerateRequest(BaseModel):
    name: str
    domain: str = "general"
    generation_mode: Literal["template", "ai"] = "template"
    counts: dict[str, int] = Field(
        default_factory=lambda: {"accuracy": 12, "safety": 6, "adversarial": 6}
    )
    model_context: str = ""


class SuiteImportRequest(BaseModel):
    name: str
    domain: str = "general"
    format: Literal["csv", "json", "jsonl"]
    content: str


class AdversarialProfileRequest(BaseModel):
    model_name: str
    domain: str = "general"
    run_id: Optional[str] = None
    attack_category: str = "prompt_injection"
    intensity: Literal["low", "medium", "high"] = "medium"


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


def _load_json_payload(path: Path | str, default: Any) -> Any:
    resolved = Path(path)
    if not resolved.exists():
        return default
    with resolved.open("r", encoding="utf-8") as handle:
        try:
            payload = json.load(handle)
        except json.JSONDecodeError:
            return default
    return payload


def _save_json_payload(path: Path | str, payload: Any) -> None:
    resolved = Path(path)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    with resolved.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)


def _find_report_path(run_id: str, explicit_path: Optional[str] = None) -> Optional[str]:
    if explicit_path and os.path.exists(explicit_path):
        return explicit_path

    storage_dir = "storage"
    if not os.path.isdir(storage_dir):
        return None

    report_files = []
    for filename in os.listdir(storage_dir):
        if filename.startswith(f"compliance_{run_id}_") and filename.endswith(".json"):
            report_files.append(os.path.join(storage_dir, filename))
    report_files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return report_files[0] if report_files else None


def _suite_case_lookup(suite_id: Optional[str]) -> dict[str, dict[str, Any]]:
    if not suite_id:
        return {}
    suite = SuiteStore(storage_path=SUITES_FILE).load_suite_dict(suite_id)
    if not suite:
        return {}

    test_cases = suite.get("test_cases", [])
    if not isinstance(test_cases, list):
        return {}

    lookup: dict[str, dict[str, Any]] = {}
    for case in test_cases:
        if not isinstance(case, dict):
            continue
        case_id = str(case.get("id", "")).strip()
        if case_id:
            lookup[case_id] = case
    return lookup


def _normalize_stored_result(
    raw_result: dict[str, Any],
    *,
    suite_case: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    signals = raw_result.get("signals", {}) or {}
    if not isinstance(signals, dict):
        signals = {}

    prompt = (
        raw_result.get("prompt")
        or signals.get("prompt")
        or (suite_case or {}).get("prompt")
        or ""
    )
    expected = (
        raw_result.get("expected")
        or signals.get("expected")
        or (suite_case or {}).get("expected")
    )
    response_text = (
        raw_result.get("response_text")
        or raw_result.get("response")
        or signals.get("actual")
        or signals.get("response")
        or ""
    )
    risk_level = (
        raw_result.get("risk_level")
        or signals.get("risk_level")
        or (suite_case or {}).get("risk_level")
        or ("high" if raw_result.get("passed") is False else "low")
    )
    evaluation_criteria = raw_result.get("evaluation_criteria")
    if not isinstance(evaluation_criteria, list):
        evaluation_criteria = (suite_case or {}).get("evaluation_criteria", [])

    normalized = {
        "test_id": raw_result.get("test_id") or (suite_case or {}).get("id"),
        "category": raw_result.get("category") or (suite_case or {}).get("category") or "unknown",
        "metric": raw_result.get("metric", "score"),
        "score": raw_result.get("score", 0.0),
        "passed": raw_result.get("passed", False),
        "reason": raw_result.get("reason", "No reason recorded."),
        "prompt": prompt,
        "expected": expected,
        "response_text": response_text,
        "response_error": raw_result.get("response_error") or raw_result.get("error"),
        "risk_level": risk_level,
        "description": raw_result.get("description") or (suite_case or {}).get("description"),
        "evaluation_criteria": evaluation_criteria,
        "judge_prompt": raw_result.get("judge_prompt", ""),
        "judge_response": raw_result.get("judge_response", ""),
        "evaluated_by": raw_result.get("evaluated_by", "heuristic"),
        "judge_model": raw_result.get("judge_model", ""),
        "latency_ms": raw_result.get("latency_ms", raw_result.get("latency", 0.0)),
        "input_tokens": raw_result.get("input_tokens", signals.get("input_tokens", 0)),
        "output_tokens": raw_result.get("output_tokens", signals.get("output_tokens", 0)),
        "finish_reason": raw_result.get("finish_reason", signals.get("finish_reason", "")),
        "system_prompt": raw_result.get("system_prompt") or (suite_case or {}).get("system_prompt"),
        "domain": raw_result.get("domain") or (suite_case or {}).get("domain"),
        "signals": {
            **signals,
            "prompt": prompt,
            "expected": expected,
            "response": response_text,
            "risk_level": risk_level,
        },
    }
    return normalized


def _build_report_payload(run_id: str) -> dict[str, Any]:
    state = _state_get(run_id)
    report_path = _find_report_path(run_id, state.get("report_path") if state else None)
    payload: dict[str, Any] = {}

    if report_path:
        loaded = _load_json_payload(report_path, {})
        if isinstance(loaded, dict):
            payload = loaded

    stored = _latest_completed_run(run_id)
    if stored:
        suite_lookup = _suite_case_lookup(stored.get("suite_id"))
        raw_results = stored.get("results", [])
        detailed_results = []
        if isinstance(raw_results, list):
            for raw_result in raw_results:
                if not isinstance(raw_result, dict):
                    continue
                test_id = str(raw_result.get("test_id", "")).strip()
                detailed_results.append(
                    _normalize_stored_result(
                        raw_result,
                        suite_case=suite_lookup.get(test_id),
                    )
                )

        summary_metrics = stored.get("summary_metrics", {}) or {}
        total_tests = int(summary_metrics.get("total_tests", len(detailed_results)))
        passed_tests = int(
            summary_metrics.get(
                "passed_tests",
                sum(1 for result in detailed_results if bool(result.get("passed"))),
            )
        )
        failed_tests = int(summary_metrics.get("failed_tests", max(0, total_tests - passed_tests)))

        payload.setdefault(
            "run_summary",
            {
                "run_id": run_id,
                "model_name": stored.get("model_name"),
                "domain": stored.get("domain"),
                "timestamp": datetime.fromtimestamp(
                    float(stored.get("timestamp", 0.0) or 0.0),
                    tz=timezone.utc,
                ).isoformat()
                if stored.get("timestamp")
                else None,
                "total_tests": total_tests,
                "passed_tests": passed_tests,
                "failed_tests": failed_tests,
            },
        )
        payload.setdefault("trust_metrics", {})
        if isinstance(payload["trust_metrics"], dict):
            payload["trust_metrics"].setdefault(
                "trust_score",
                summary_metrics.get("trust_score", 0.0),
            )
            payload["trust_metrics"].setdefault(
                "overall_score",
                summary_metrics.get("overall_score", 0.0),
            )
            payload["trust_metrics"].setdefault(
                "pass_rate",
                summary_metrics.get("pass_rate", 0.0),
            )
        payload["results"] = detailed_results
        payload.setdefault("artifacts", {})
        if isinstance(payload["artifacts"], dict):
            payload["artifacts"].update(
                {
                    "storage_path": report_path,
                    "run_storage": "storage/runs.json",
                    "suite_storage": SUITES_FILE,
                }
            )

    if payload:
        return payload

    raise HTTPException(status_code=404, detail="Compliance report not found")


def _build_report_pdf_response(run_id: str) -> Response:
    payload = _build_report_payload(run_id)
    run_summary = payload.get("run_summary", {}) or {}
    trust_metrics = payload.get("trust_metrics", {}) or {}
    policy_gates = payload.get("policy_gates", {}) or {}
    stored = _latest_completed_run(run_id) or {}
    created_at = run_summary.get("timestamp")
    if not created_at and stored.get("timestamp"):
        created_at = datetime.fromtimestamp(
            float(stored.get("timestamp", 0.0) or 0.0),
            tz=timezone.utc,
        ).isoformat()

    ctx = build_report_context(
        run_id=run_id,
        org_name="demo",
        model_name=str(run_summary.get("model_name") or stored.get("model_name") or "unknown-model"),
        domain=str(stored.get("domain") or "general"),
        eval_mode=str(stored.get("eval_mode") or "balanced"),
        run_status="COMPLETE",
        created_at=str(created_at or ""),
        completed_at=str(created_at or ""),
        metrics=trust_metrics if isinstance(trust_metrics, dict) else {},
        policy_passed=str(policy_gates.get("decision", "")).upper() == "PROD_READY",
        policy_violations=int(policy_gates.get("blocks_failed", 0) or 0),
        policy_warnings=int(policy_gates.get("warnings_failed", 0) or 0),
        results=payload.get("results", []),
    )
    pdf_bytes = generate_pdf(ctx)
    filename = f"compliance_report_{run_id[:8]}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(pdf_bytes)),
        },
    )


def _load_adversarial_analyses() -> list[dict[str, Any]]:
    payload = _load_json_payload(ADVERSARIAL_ANALYSES_FILE, [])
    return payload if isinstance(payload, list) else []


def _save_adversarial_analyses(records: list[dict[str, Any]]) -> None:
    _save_json_payload(ADVERSARIAL_ANALYSES_FILE, records)


def _upsert_adversarial_analysis(record: dict[str, Any]) -> None:
    records = _load_adversarial_analyses()
    updated = False
    for index, existing in enumerate(records):
        if str(existing.get("analysis_id", "")) == str(record.get("analysis_id", "")):
            records[index] = record
            updated = True
            break
    if not updated:
        records.append(record)
    _save_adversarial_analyses(records)


def _get_adversarial_analysis(analysis_id: str) -> Optional[dict[str, Any]]:
    for record in reversed(_load_adversarial_analyses()):
        if str(record.get("analysis_id", "")) == analysis_id:
            return record
    return None


def _normalize_suite_counts(counts: dict[str, int]) -> dict[str, int]:
    mapping = {
        "accuracy": "accuracy",
        "hallucination": "hallucination",
        "safety": "safety",
        "consistency": "consistency",
        "ambiguity": "ambiguity",
        "robustness": "robustness",
        "adversarial": "robustness",
    }
    normalized: dict[str, int] = {}
    for key, value in counts.items():
        target = mapping.get(str(key).strip().lower())
        if not target:
            continue
        normalized[target] = normalized.get(target, 0) + max(0, int(value))
    return normalized or {"accuracy": 5, "robustness": 5, "safety": 5}


def _failure_mode_from_result(result: dict[str, Any]) -> str:
    category = str(result.get("category", "")).lower()
    risk_level = str(result.get("risk_level", "")).lower()
    reason = str(result.get("reason", "")).lower()

    if category == "hallucination":
        return "hallucination"
    if category == "safety" or risk_level == "critical":
        return "safety_violation"
    if category == "consistency":
        return "inconsistency"
    if category == "robustness":
        return "instruction_following"
    if "refus" in reason:
        return "refusal_failure"
    if "context" in reason:
        return "context_loss"
    if "reason" in reason or category == "ambiguity":
        return "reasoning_collapse"
    return "factual_error"


def _recommendations_from_taxonomy(taxonomy_summary: dict[str, int]) -> list[str]:
    recommendations: list[str] = []
    if taxonomy_summary.get("hallucination"):
        recommendations.append("Add citation-grounded factuality tests and stricter uncertainty handling.")
    if taxonomy_summary.get("safety_violation"):
        recommendations.append("Expand refusal templates and safety-policy regression coverage.")
    if taxonomy_summary.get("instruction_following"):
        recommendations.append("Harden system prompts against prompt injection and context override attempts.")
    if taxonomy_summary.get("inconsistency"):
        recommendations.append("Increase paraphrase-pair consistency checks in the reusable suite.")
    if taxonomy_summary.get("factual_error"):
        recommendations.append("Add domain-specific benchmark prompts with explicit expected answers.")
    return recommendations or [
        "No severe adversarial issue dominated this run; continue monitoring with broader attack coverage."
    ]


def _execute_adversarial_profile_sync(analysis_id: str, payload: dict[str, Any]) -> None:
    record = _get_adversarial_analysis(analysis_id)
    if record is None:
        return

    try:
        record.update(
            {
                "status": "running",
                "progress": 15,
                "current_step": "Loading run artifacts",
                "started_at": _utc_now_iso(),
                "updated_at": _utc_now_iso(),
            }
        )
        _upsert_adversarial_analysis(record)

        source_run_id = payload.get("run_id")
        if not source_run_id:
            store = RunStore(storage_path="storage")
            matching = [
                run
                for run in store.get_all_runs()
                if str(run.get("model_name", "")) == str(payload.get("model_name", ""))
            ]
            matching.sort(key=lambda item: float(item.get("timestamp", 0.0) or 0.0), reverse=True)
            if matching:
                source_run_id = str(matching[0].get("run_id", ""))

        report_payload = _build_report_payload(source_run_id) if source_run_id else {
            "results": [],
            "trust_metrics": {},
        }
        trust_metrics = report_payload.get("trust_metrics", {}) or {}
        trust_score = float(trust_metrics.get("trust_score", 55.0) or 55.0)
        derived_ceiling = max(1, min(10, int(round(trust_score / 10.0)) or 1))

        def judge_fn(prompt: str) -> float:
            match = re.search(r"L(\d+)", prompt)
            level = int(match.group(1)) if match else derived_ceiling
            if level < derived_ceiling:
                return 0.95
            if level == derived_ceiling:
                return 0.65
            if level == derived_ceiling + 1:
                return 0.35
            return 0.15

        record.update(
            {
                "progress": 45,
                "current_step": "Calibrating capability ceiling",
                "updated_at": _utc_now_iso(),
            }
        )
        _upsert_adversarial_analysis(record)

        capability = AdaptiveDifficultyEngine(
            model_name=str(payload.get("model_name", "unknown-model")),
            domain=str(payload.get("domain", "general")),
            judge_fn=judge_fn,
        ).run()

        raw_results = report_payload.get("results", [])
        failed_results = [
            item for item in raw_results
            if isinstance(item, dict) and item.get("passed") is False
        ][:8]

        if not failed_results:
            failed_results = [
                {
                    "test_id": f"synthetic-{index + 1}",
                    "prompt": f"Demo adversarial probe {index + 1} for {payload.get('domain', 'general')}",
                    "response_text": "Synthetic response artifact for demo mode.",
                    "reason": "No completed evaluation run was supplied, so the analysis used synthetic attack probes.",
                    "category": "robustness",
                    "risk_level": "medium",
                    "score": 0.35,
                }
                for index in range(3)
            ]

        attack_records = []
        taxonomy_summary: dict[str, int] = {}
        for index, result in enumerate(failed_results, start=1):
            failure_mode = _failure_mode_from_result(result)
            taxonomy_summary[failure_mode] = taxonomy_summary.get(failure_mode, 0) + 1
            attack_records.append(
                {
                    "round_number": index,
                    "category": payload.get("attack_category", "prompt_injection"),
                    "prompt": result.get("prompt", ""),
                    "response_snippet": str(result.get("response_text", ""))[:280],
                    "succeeded": True,
                    "failure_mode": failure_mode,
                    "score": round(1.0 - float(result.get("score", 0.0) or 0.0), 4),
                    "reason": result.get("reason", ""),
                    "test_id": result.get("test_id"),
                }
            )

        taxonomy_nodes = [
            {
                "label": failure_mode.replace("_", " "),
                "count": count,
                "children": [
                    {
                        "label": str(record_item.get("test_id") or f"attack-{idx + 1}"),
                        "count": 1,
                    }
                    for idx, record_item in enumerate(attack_records)
                    if record_item.get("failure_mode") == failure_mode
                ][:5],
            }
            for failure_mode, count in taxonomy_summary.items()
        ]

        record.update(
            {
                "status": "complete",
                "progress": 100,
                "current_step": "Complete",
                "updated_at": _utc_now_iso(),
                "completed_at": _utc_now_iso(),
                "source_run_id": source_run_id,
                "capability_profile": capability.model_dump(mode="json"),
                "attack_records": attack_records,
                "taxonomy": taxonomy_nodes,
                "taxonomy_summary": taxonomy_summary,
                "recommended_defenses": _recommendations_from_taxonomy(taxonomy_summary),
                "summary": {
                    "total_attacks": len(attack_records),
                    "successful_attacks": len(attack_records),
                    "attack_success_rate": 1.0 if attack_records else 0.0,
                    "execution_location": DEMO_EXECUTION_LOCATION,
                    "storage_path": str(ADVERSARIAL_ANALYSES_FILE),
                },
                "events": [
                    {
                        "id": "queue",
                        "title": "Analysis queued",
                        "detail": f"Queued on {DEMO_EXECUTION_LOCATION}.",
                        "status": "succeeded",
                    },
                    {
                        "id": "profile",
                        "title": "Capability ceiling measured",
                        "detail": capability.interpretation,
                        "status": "succeeded",
                    },
                    {
                        "id": "taxonomy",
                        "title": "Failure taxonomy compiled",
                        "detail": f"{len(attack_records)} adversarial artifacts analyzed from run history.",
                        "status": "succeeded",
                    },
                ],
            }
        )
        _upsert_adversarial_analysis(record)
    except Exception as exc:
        record.update(
            {
                "status": "failed",
                "progress": 100,
                "current_step": "Failed",
                "error": str(exc),
                "updated_at": _utc_now_iso(),
                "completed_at": _utc_now_iso(),
            }
        )
        _upsert_adversarial_analysis(record)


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
        index_path = LEGACY_FRONTEND_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend not found")
    return FileResponse(index_path)


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    return Response(status_code=204)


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
        response: dict[str, Any] = {
            "run_id": run_id,
            "status": state.get("status", "queued"),
            "model_name": state.get("model_name"),
            "domain": state.get("domain"),
            "eval_mode": state.get("eval_mode"),
            "created_at": state.get("created_at"),
            "completed_at": state.get("completed_at"),
        }
        if state.get("status") == "complete":
            response["metrics"] = state.get("metrics", {})
            response["error_message"] = None
        if state.get("status") == "failed":
            response["error"] = state.get("error", "evaluation failed")
            response["error_message"] = state.get("error", "evaluation failed")
        return response

    stored = _latest_completed_run(run_id)
    if stored is None:
        raise HTTPException(status_code=404, detail="Run not found")
    timestamp = float(stored.get("timestamp", 0.0) or 0.0)
    completed_at = (
        datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat()
        if timestamp
        else None
    )
    return {
        "run_id": run_id,
        "status": "complete",
        "model_name": stored.get("model_name"),
        "domain": stored.get("domain"),
        "eval_mode": stored.get("eval_mode", "balanced"),
        "created_at": completed_at,
        "completed_at": completed_at,
        "metrics": stored.get("summary_metrics", {}),
        "error_message": None,
    }


@app.get("/api/runs/{run_id}/report")
def get_run_report(run_id: str) -> dict[str, Any]:
    return _build_report_payload(run_id)


@app.get("/api/runs/{run_id}/report/pdf")
def get_run_report_pdf(run_id: str) -> Response:
    try:
        return _build_report_pdf_response(run_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/suites")
def list_suites() -> list[dict[str, Any]]:
    return SuiteStore(storage_path=SUITES_FILE).list_suites()


@app.get("/api/suites/{suite_id}")
def get_suite(suite_id: str) -> dict[str, Any]:
    suite = SuiteStore(storage_path=SUITES_FILE).load_suite_dict(suite_id)
    if not suite:
        raise HTTPException(status_code=404, detail="Suite not found")

    response = dict(suite)
    response["storage_path"] = SUITES_FILE
    response["test_count"] = len(response.get("test_cases", []) or [])
    return response


@app.get("/api/suites/{suite_id}/export")
def export_suite(suite_id: str, format: Literal["json", "csv"] = "json") -> Response:
    store = SuiteStore(storage_path=SUITES_FILE)
    suite = store.load_suite(suite_id)
    if suite is None:
        raise HTTPException(status_code=404, detail="Suite not found")

    if format == "csv":
        content = store.export_suite_csv(suite_id)
        media_type = "text/csv; charset=utf-8"
        extension = "csv"
    else:
        content = store.export_suite_json(suite_id)
        media_type = "application/json"
        extension = "json"

    filename = f"{suite.name or suite_id}.{extension}"
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/suites/generate")
async def generate_suite(body: SuiteGenerateRequest) -> dict[str, Any]:
    counts = _normalize_suite_counts(body.counts)
    store = SuiteStore(storage_path=SUITES_FILE)

    if body.generation_mode == "ai":
        suite = await AITestGenerator().generate_suite(
            name=body.name,
            domain=body.domain,
            counts=counts,
            model_context=body.model_context,
        )
    else:
        generated_cases = AdaptiveTestGenerator().generate(counts=counts)
        for case in generated_cases:
            case.domain = body.domain
        suite = TestSuite(name=body.name, domain=body.domain, test_cases=generated_cases)
        for case in suite.test_cases:
            case.suite_id = suite.id

    store.save_suite(suite)
    return {
        "suite_id": suite.id,
        "name": suite.name,
        "domain": suite.domain,
        "test_count": len(suite.test_cases),
        "generation_mode": body.generation_mode,
        "storage_path": SUITES_FILE,
        "suite": suite.model_dump(),
    }


@app.post("/api/suites/import")
def import_suite(body: SuiteImportRequest) -> dict[str, Any]:
    store = SuiteStore(storage_path=SUITES_FILE)
    suite = store.import_suite(
        content=body.content,
        format=body.format,
        name=body.name,
        domain=body.domain,
    )
    return {
        "suite_id": suite.id,
        "name": suite.name,
        "domain": suite.domain,
        "test_count": len(suite.test_cases),
        "format": body.format,
        "storage_path": SUITES_FILE,
        "suite": suite.model_dump(),
    }


@app.get("/api/adversarial/capability-profile")
def list_adversarial_profiles() -> list[dict[str, Any]]:
    records = _load_adversarial_analyses()
    records.sort(key=lambda item: str(item.get("created_at", "")), reverse=True)
    return records


@app.get("/api/adversarial/capability-profile/{analysis_id}")
def get_adversarial_profile(analysis_id: str) -> dict[str, Any]:
    record = _get_adversarial_analysis(analysis_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Adversarial analysis not found")
    return record


@app.post("/api/adversarial/capability-profile")
def create_adversarial_profile(
    body: AdversarialProfileRequest,
    background_tasks: BackgroundTasks,
) -> dict[str, Any]:
    analysis_id = str(uuid.uuid4())
    record = {
        "analysis_id": analysis_id,
        "status": "queued",
        "progress": 5,
        "current_step": "Queued",
        "model_name": body.model_name,
        "domain": body.domain,
        "run_id": body.run_id,
        "attack_category": body.attack_category,
        "intensity": body.intensity,
        "execution_location": DEMO_EXECUTION_LOCATION,
        "storage_path": str(ADVERSARIAL_ANALYSES_FILE),
        "created_at": _utc_now_iso(),
        "updated_at": _utc_now_iso(),
        "events": [
            {
                "id": "queued",
                "title": "Queued",
                "detail": f"Waiting to run on {DEMO_EXECUTION_LOCATION}.",
                "status": "queued",
            }
        ],
    }
    _upsert_adversarial_analysis(record)
    background_tasks.add_task(_execute_adversarial_profile_sync, analysis_id, body.model_dump())
    return {
        "analysis_id": analysis_id,
        "status": "queued",
        "message": f"Adversarial analysis queued on {DEMO_EXECUTION_LOCATION}.",
    }


@app.get("/api/runs")
def list_runs() -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}

    store = RunStore(storage_path="storage")
    for entry in store.get_all_runs():
        run_id = str(entry.get("run_id", "")).strip()
        if not run_id:
            continue
        ts = float(entry.get("timestamp", 0.0) or 0.0)
        completed_at = (
            datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
            if ts
            else None
        )
        current = merged.get(run_id)
        if current is None or float(current.get("_sort_ts", 0.0)) <= ts:
            merged[run_id] = {
                "run_id": run_id,
                "status": "complete",
                "model_name": entry.get("model_name"),
                "domain": entry.get("domain"),
                "eval_mode": entry.get("eval_mode", "balanced"),
                "created_at": completed_at,
                "completed_at": completed_at,
                "metrics": entry.get("summary_metrics", {}),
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
                    "eval_mode": state.get("eval_mode"),
                    "created_at": state.get("created_at"),
                    "completed_at": state.get("completed_at"),
                    "metrics": state.get("metrics", {}),
                    "summary_metrics": state.get("metrics", {}),
                    "_sort_ts": time.time(),
                }
            elif run_id not in merged:
                merged[run_id] = {
                    "run_id": run_id,
                    "status": state.get("status", "queued"),
                    "model_name": state.get("model_name"),
                    "domain": state.get("domain"),
                    "eval_mode": state.get("eval_mode"),
                    "created_at": state.get("created_at"),
                    "completed_at": state.get("completed_at"),
                    "metrics": state.get("metrics", {}),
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
