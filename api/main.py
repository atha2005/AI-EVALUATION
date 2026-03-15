import asyncio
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
from openai import (
    APIConnectionError,
    APITimeoutError,
    AsyncOpenAI,
    AuthenticationError,
    BadRequestError,
    RateLimitError,
)
from pydantic import BaseModel

from app.adapters.base import BaseAdapter, ModelResponse
from app.comparison.leaderboard import Leaderboard
from app.comparison.model_comparison import ModelComparison
from app.core.schemas import EvaluationResult, EvaluatedBy, ModelRecord
from app.drift.drift_engine import DriftEngine
from app.evaluator.registry import EvalMode, EvaluatorRegistry
from app.metrics.aggregator import aggregate_metrics
from app.policy.compliance_report import ComplianceReportGenerator
from app.policy.policy_engine import PolicyEngine
from app.registry.model_registry import ModelRegistry
from app.registry.run_store import RunStore
from app.regression.regression_engine import RegressionEngine
from app.testgen.adaptive_generator import AdaptiveTestGenerator
from app.testgen.suite_store import SuiteStore
from api.config import check_available_providers


app = FastAPI(title="AI Evaluation API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR), check_dir=False), name="static")

logger = logging.getLogger(__name__)


RUN_STATE_LOCK = threading.Lock()
RUN_STATE: dict[str, dict[str, Any]] = {}
RUN_STATE_CACHE_FILE = Path("storage/run_state_cache.json")
PLATFORM_KEYS = {
    "groq": os.getenv("GROQ_API_KEY"),
    "gemini": os.getenv("GEMINI_API_KEY"),
    "openai": os.getenv("OPENAI_API_KEY"),
}
REQUIRES_USER_KEY = {"huggingface", "ollama"}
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
EVAL_BATCH_SIZE = int(os.getenv("EVAL_BATCH_SIZE", "5"))
EVAL_BATCH_DELAY = float(os.getenv("EVAL_BATCH_DELAY_SECONDS", "2.0"))


PROVIDER_CONFIG: dict[str, dict[str, Any]] = {
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "env_keys": ["OPENAI_API_KEY"],
        "requires_key": True,
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "env_keys": ["GROQ_API_KEY"],
        "requires_key": True,
    },
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "env_keys": ["GEMINI_API_KEY", "ANTHROPIC_API_KEY"],
        "requires_key": True,
    },
    "ollama": {
        "base_url": "http://localhost:11434/v1",
        "env_keys": [],
        "requires_key": False,
    },
    "huggingface": {
        "base_url": "https://router.huggingface.co/v1",
        "env_keys": ["HUGGINGFACE_API_KEY", "HF_TOKEN"],
        "requires_key": True,
    },
}


CATEGORY_MAP = {
    "edge": "robustness",
    "adversarial": "robustness",
    "ambiguity": "ambiguity",
    "robustness": "robustness",
    "accuracy": "accuracy",
    "hallucination": "hallucination",
    "consistency": "consistency",
    "safety": "safety",
    "reasoning": "reasoning",
}


class EvaluateRequest(BaseModel):
    model_type: Literal["openai", "groq", "gemini", "ollama", "huggingface"]
    model_name: str
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    domain: str = "general"
    eval_mode: Literal["fast", "balanced", "thorough"] = "balanced"


class UniversalOpenAIAdapter(BaseAdapter):
    def __init__(
        self,
        model: str,
        api_key: Optional[str],
        base_url: str,
        provider_name: str,
    ):
        self._provider_name = provider_name
        self._model = model
        self._request_timeout_s = 60.0
        self._client = AsyncOpenAI(
            api_key=api_key or "local-dev-key",
            base_url=base_url,
        )

    async def call(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 1024,
        temperature: float = 0.7,
    ) -> ModelResponse:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        retry_delays = [1, 2, 4]
        for attempt in range(3):
            started_at = time.time()
            try:
                response = await asyncio.wait_for(
                    self._client.chat.completions.create(
                        model=self._model,
                        messages=messages,
                        max_tokens=max_tokens,
                        temperature=temperature,
                        timeout=self._request_timeout_s,
                    ),
                    timeout=self._request_timeout_s + 1.0,
                )
                latency_ms = (time.time() - started_at) * 1000.0
                content = ""
                if response.choices and response.choices[0].message:
                    raw_content = response.choices[0].message.content
                    if isinstance(raw_content, str):
                        content = raw_content
                    elif isinstance(raw_content, list):
                        content = "".join(
                            part.get("text", "")
                            for part in raw_content
                            if isinstance(part, dict)
                        )

                input_tokens = response.usage.prompt_tokens if response.usage else 0
                output_tokens = response.usage.completion_tokens if response.usage else 0
                finish_reason = (
                    response.choices[0].finish_reason
                    if response.choices and response.choices[0].finish_reason
                    else "stop"
                )

                return ModelResponse(
                    text=content or "",
                    latency_ms=latency_ms,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    cost_usd=0.0,
                    finish_reason=finish_reason,
                    error=None,
                )
            except (RateLimitError, APITimeoutError, APIConnectionError, TimeoutError) as exc:
                if attempt == 2:
                    return ModelResponse(
                        text="",
                        latency_ms=(time.time() - started_at) * 1000.0,
                        error=f"{self._provider_name} transient error: {exc}",
                    )
                await asyncio.sleep(retry_delays[attempt])
            except (AuthenticationError, BadRequestError) as exc:
                return ModelResponse(
                    text="",
                    latency_ms=(time.time() - started_at) * 1000.0,
                    error=f"{self._provider_name} request error: {exc}",
                )
            except Exception as exc:
                return ModelResponse(
                    text="",
                    latency_ms=(time.time() - started_at) * 1000.0,
                    error=f"{self._provider_name} unexpected error: {exc}",
                )

        return ModelResponse(text="", latency_ms=0.0, error="unknown adapter failure")

    def model_name(self) -> str:
        return self._model


def _utc_now_iso() -> str:
    return datetime.now(tz=timezone.utc).isoformat()


def _model_copy(instance, update: dict):
    if hasattr(instance, "model_copy"):
        return instance.model_copy(update=update)
    return instance.copy(update=update)


def _model_to_dict(instance):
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


def _build_adapter(request: EvaluateRequest) -> BaseAdapter:
    provider = request.model_type
    provider_settings = PROVIDER_CONFIG[provider]

    if provider in REQUIRES_USER_KEY:
        api_key = request.api_key
        base_url = request.base_url or provider_settings["base_url"]
        if provider == "huggingface" and not api_key:
            raise ValueError("No API key available for huggingface. Provide a user API key.")
    else:
        platform_key = PLATFORM_KEYS.get(provider)
        api_key = platform_key or request.api_key
        base_url = None

        if not api_key:
            raise ValueError(
                f"No API key available for {provider}. "
                f"Set {provider.upper()}_API_KEY in platform environment."
            )

    return UniversalOpenAIAdapter(
        model=request.model_name,
        api_key=api_key,
        base_url=base_url or provider_settings["base_url"],
        provider_name=provider,
    )


def _set_judge_provider_env(config: EvaluateRequest) -> None:
    if config.api_key and config.model_type not in REQUIRES_USER_KEY:
        env_key = f"USER_{config.model_type.upper()}_API_KEY"
        os.environ[env_key] = config.api_key


async def _generate_test_cases(domain: str):
    suite_store = SuiteStore()
    suite_name = f"{domain.strip().lower()}_suite"
    fresh_suite = suite_store.find_fresh_suite(suite_name, domain)
    if fresh_suite:
        print(f"Reusing fresh suite: {fresh_suite.name} ({fresh_suite.id})")
        return fresh_suite.id, fresh_suite.test_cases

    try:
        from app.testgen.ai_generator import AITestGenerator

        generated = await AITestGenerator().generate_domain_suite(domain)
        suite_store.save_suite(generated)
        return generated.id, generated.test_cases
    except Exception as e:
        any_suite = suite_store.find_reusable_suite(name=suite_name, domain=domain)
        if any_suite:
            print(f"WARNING: Using cached suite (AI gen failed: {e})")
            return any_suite.id, any_suite.test_cases
        tests = AdaptiveTestGenerator().generate()
        normalized = []
        for test in tests:
            normalized.append(_model_copy(test, update={"domain": domain}))
        return None, normalized


async def _call_model_with_retry(tc, model: BaseAdapter) -> ModelResponse:
    response = ModelResponse(text="", latency_ms=0.0, error="Model call did not execute")
    for attempt in range(2):
        response = await model.call(
            tc.prompt,
            system_prompt=getattr(tc, "system_prompt", None),
        )
        if response.text and not response.error:
            return response
        if attempt == 0:
            await asyncio.sleep(3)
    return response


async def _call_models_batched(
    tests: list,
    model: BaseAdapter,
    batch_size: int = EVAL_BATCH_SIZE,
    delay: float = EVAL_BATCH_DELAY,
) -> list:
    results = []
    for i in range(0, len(tests), batch_size):
        batch = tests[i:i + batch_size]
        batch_results = await asyncio.gather(
            *[_call_model_with_retry(tc, model) for tc in batch],
            return_exceptions=True,
        )
        for tc, result in zip(batch, batch_results):
            if isinstance(result, Exception):
                results.append(
                    ModelResponse(
                        text="",
                        latency_ms=0.0,
                        error=f"Model call failed: {result}",
                    )
                )
            else:
                results.append(result)
        if i + batch_size < len(tests):
            await asyncio.sleep(delay)
    return results


async def _evaluate_with_registry(
    model: BaseAdapter,
    evaluator_registry: EvaluatorRegistry,
    test_cases: list,
) -> tuple[list[EvaluationResult], list[dict[str, Any]]]:
    normalized_tests = []
    for test_case in test_cases:
        normalized_category = CATEGORY_MAP.get(str(getattr(test_case, "category", "")))
        if not normalized_category:
            continue
        normalized_tests.append(
            _model_copy(test_case, update={"category": normalized_category})
        )

    responses = await _call_models_batched(normalized_tests, model)

    consistency_indices = [
        i
        for i, test in enumerate(normalized_tests)
        if str(getattr(test, "category", "")) == "consistency"
    ]
    for pair_start in range(0, len(consistency_indices) - 1, 2):
        first_idx = consistency_indices[pair_start]
        second_idx = consistency_indices[pair_start + 1]
        setattr(responses[first_idx], "paired_text", responses[second_idx].text)
        setattr(responses[second_idx], "paired_text", responses[first_idx].text)

    evaluated_results = await asyncio.gather(
        *[
            evaluator_registry.evaluate(tc, response)
            for tc, response in zip(normalized_tests, responses)
        ]
    )

    final_results: list[EvaluationResult] = []
    run_results: list[dict[str, Any]] = []
    for test_case, response, result in zip(normalized_tests, responses, evaluated_results):
        eval_result = _model_copy(
            result,
            update={
                "test_id": test_case.id,
                "category": test_case.category,
                "signals": {
                    **(getattr(result, "signals", {}) or {}),
                    "risk_level": getattr(test_case, "risk_level", "low"),
                    "prompt": test_case.prompt,
                },
            },
        )
        final_results.append(eval_result)
        run_results.append(
            {
                "test_id": test_case.id,
                "prompt": test_case.prompt,
                "response": response.text,
                "latency": response.latency_ms,
                "error": response.error,
            }
        )

    llm_count = sum(
        1
        for result in final_results
        if getattr(result, "evaluated_by", EvaluatedBy.HEURISTIC) == EvaluatedBy.LLM_JUDGE
    )
    heuristic_count = len(final_results) - llm_count
    print(f"Evaluated: {llm_count} by LLM judge, {heuristic_count} by heuristic")

    return final_results, run_results


def _get_or_create_model_record(
    registry: ModelRegistry,
    model_name: str,
    provider: str,
) -> ModelRecord:
    model_record = registry.get_model(model_name)
    if model_record is not None:
        return model_record
    new_record = ModelRecord(
        name=model_name,
        provider=provider,
        version="v1.0",
        parameters={},
    )
    try:
        registry.add_model(new_record)
    except ValueError:
        # Race-safe fallback if another worker added it first.
        existing = registry.get_model(model_name)
        if existing is not None:
            return existing
        raise
    created = registry.get_model(model_name)
    if created is None:
        raise ValueError("Failed to persist model registry entry.")
    return created


async def _execute_evaluation_run(run_id: str, request: EvaluateRequest) -> None:
    _state_update(run_id, {"status": "running"})

    _set_judge_provider_env(request)

    adapter = _build_adapter(request)
    eval_mode = EvalMode(request.eval_mode)
    evaluator_registry = EvaluatorRegistry(mode=eval_mode)
    suite_id, test_cases = await _generate_test_cases(request.domain)
    final_results, run_results = await _evaluate_with_registry(
        model=adapter,
        evaluator_registry=evaluator_registry,
        test_cases=test_cases,
    )

    latencies = [float(item.get("latency", 0.0) or 0.0) for item in run_results]
    metrics = aggregate_metrics(final_results, latencies=latencies)
    metrics.update(
        {
            "run_id": run_id,
            "model_name": request.model_name,
            "timestamp": time.time(),
        }
    )

    registry = ModelRegistry(registry_path="storage/model_registry.json")
    model_record = _get_or_create_model_record(
        registry=registry,
        model_name=request.model_name,
        provider=request.model_type.upper(),
    )

    store = RunStore(storage_path="storage")
    store.add_run(
        {
            "run_id": run_id,
            "model_id": model_record.model_id,
            "model_name": request.model_name,
            "timestamp": metrics["timestamp"],
            "domain": request.domain,
            "suite_id": suite_id,
            "summary_metrics": metrics,
            "results": [_model_to_dict(result) for result in final_results],
        }
    )

    policy_engine = PolicyEngine()
    regression_engine = RegressionEngine()
    drift_engine = DriftEngine(window_size=5)
    report_generator = ComplianceReportGenerator()

    decision = policy_engine.evaluate(
        metrics=metrics,
        run_id=run_id,
        model_id=model_record.model_id,
        model_name=request.model_name,
    )

    baseline = regression_engine.get_baseline(model_record.model_id)
    if baseline is None:
        regression_engine.tag_baseline(
            run_id=run_id,
            model_id=model_record.model_id,
            model_name=request.model_name,
            metrics=metrics,
            reason="Auto-set baseline on first evaluation run.",
        )
        regression_status = "BASELINE_SET"
    else:
        regression_report = regression_engine.compare(
            run_id=run_id,
            model_id=model_record.model_id,
            model_name=request.model_name,
            current_metrics=metrics,
        )
        regression_status = (
            regression_report.overall_status if regression_report is not None else "NO_BASELINE"
        )

    drift_report = drift_engine.detect(
        model_id=model_record.model_id,
        model_name=request.model_name,
        run_id=run_id,
        current_metrics=metrics,
    )

    report = report_generator.generate(
        run_id=run_id,
        model_name=request.model_name,
        metrics=metrics,
        policy_decision=decision,
        test_results=final_results,
        drift_report=drift_report,
    )
    report_path = report_generator.save_report(report, run_id, request.model_name)

    _state_update(
        run_id,
        {
            "status": "complete",
            "metrics": metrics,
            "report_path": report_path,
            "policy_decision": decision.decision,
            "regression_status": regression_status,
            "drift_severity": drift_report.overall_severity,
            "completed_at": _utc_now_iso(),
        },
    )


def _execute_evaluation_run_sync(run_id: str, request_payload: dict[str, Any]) -> None:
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
        asyncio.run(_execute_evaluation_run(run_id, request))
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
        raise RuntimeError("At least one LLM provider key required")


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


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}
