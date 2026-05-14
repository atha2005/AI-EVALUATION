"""Shared evaluation runner service.

Extracted from api/main.py so the same evaluation pipeline can be driven
by the HTTP API (api/main.py), the CLI entrypoint (app/main.py), and Celery
tasks in Phase 3.

Public surface:
    run_evaluation(config, *, adapter_override, storage_path, org_id, db_session) -> dict

P3-017 adds optional PostgreSQL persistence via repositories.  When both
``org_id`` and ``db_session`` are supplied, runs, suites, results, and policy
decisions are persisted to the database.  JSON write paths are bypassed for
new writes when the repository path is active; JSON stores remain available
as read-only fallback and migration verification sources.
"""

from __future__ import annotations

import asyncio
import json
import os
import time
import uuid
from typing import Any, Optional

from openai import (
    APIConnectionError,
    APITimeoutError,
    AsyncOpenAI,
    AuthenticationError,
    BadRequestError,
    RateLimitError,
)

from app.adapters.base import BaseAdapter, ModelResponse
from app.core.schemas import EvaluatedBy, EvaluationResult, ModelRecord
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


# ---------------------------------------------------------------------------
# Provider configuration (moved from api/main.py)
# ---------------------------------------------------------------------------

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

PLATFORM_KEYS: dict[str, Optional[str]] = {
    "groq": os.getenv("GROQ_API_KEY"),
    "gemini": os.getenv("GEMINI_API_KEY"),
    "openai": os.getenv("OPENAI_API_KEY"),
}

REQUIRES_USER_KEY: set[str] = {"huggingface", "ollama"}

CATEGORY_MAP: dict[str, str] = {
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

EVAL_BATCH_SIZE = int(os.getenv("EVAL_BATCH_SIZE", "5"))
EVAL_BATCH_DELAY = float(os.getenv("EVAL_BATCH_DELAY_SECONDS", "2.0"))


# ---------------------------------------------------------------------------
# Universal adapter (moved from api/main.py)
# ---------------------------------------------------------------------------

class UniversalOpenAIAdapter(BaseAdapter):
    """OpenAI-compatible adapter that works with Groq, Gemini, Ollama, etc."""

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


# ---------------------------------------------------------------------------
# Internal helpers (moved from api/main.py)
# ---------------------------------------------------------------------------

def _model_copy(instance: Any, update: dict) -> Any:
    if hasattr(instance, "model_copy"):
        return instance.model_copy(update=update)
    return instance.copy(update=update)


def _model_to_dict(instance: Any) -> dict:
    if hasattr(instance, "model_dump"):
        return instance.model_dump()
    return instance.dict()


def _serialize_detailed_result(
    test_case: Any,
    response: ModelResponse,
    result: EvaluationResult,
) -> dict[str, Any]:
    payload = _model_to_dict(result)
    signals = dict(payload.get("signals") or {})
    signals.setdefault("prompt", getattr(test_case, "prompt", ""))
    signals.setdefault("expected", getattr(test_case, "expected", None))
    signals.setdefault("response", response.text)
    signals["response_error"] = response.error
    signals["input_tokens"] = response.input_tokens
    signals["output_tokens"] = response.output_tokens
    signals["finish_reason"] = response.finish_reason
    if payload.get("latency_ms") is not None:
        signals["evaluation_latency_ms"] = payload.get("latency_ms")

    payload.update(
        {
            "prompt": getattr(test_case, "prompt", ""),
            "expected": getattr(test_case, "expected", None),
            "response_text": response.text,
            "response_error": response.error,
            "risk_level": getattr(test_case, "risk_level", "low"),
            "description": getattr(test_case, "description", None),
            "evaluation_criteria": list(getattr(test_case, "evaluation_criteria", []) or []),
            "system_prompt": getattr(test_case, "system_prompt", None),
            "domain": getattr(test_case, "domain", None),
            "input_tokens": response.input_tokens,
            "output_tokens": response.output_tokens,
            "finish_reason": response.finish_reason,
            "latency_ms": response.latency_ms,
            "signals": signals,
        }
    )
    return payload


def _set_judge_provider_env(model_type: str, api_key: Optional[str]) -> None:
    if api_key and model_type not in REQUIRES_USER_KEY:
        env_key = f"USER_{model_type.upper()}_API_KEY"
        os.environ[env_key] = api_key


def _build_adapter(config: dict) -> BaseAdapter:
    provider = config.get("model_type", "")
    model_name = config.get("model_name", "")
    api_key = config.get("api_key") or ""
    base_url = config.get("base_url") or ""
    provider_settings = PROVIDER_CONFIG[provider]

    if provider in REQUIRES_USER_KEY:
        resolved_key: Optional[str] = api_key or None
        resolved_base = base_url or provider_settings["base_url"]
        if provider == "huggingface" and not resolved_key:
            raise ValueError("No API key available for huggingface. Provide a user API key.")
    else:
        platform_key = PLATFORM_KEYS.get(provider)
        resolved_key = platform_key or api_key or None
        resolved_base = base_url or None

        if not resolved_key:
            raise ValueError(
                f"No API key available for {provider}. "
                f"Set {provider.upper()}_API_KEY in platform environment."
            )

    return UniversalOpenAIAdapter(
        model=model_name,
        api_key=resolved_key,
        base_url=resolved_base or provider_settings["base_url"],
        provider_name=provider,
    )


def _estimate_storage_bytes(*payloads: Any) -> int:
    total = 0
    for payload in payloads:
        total += len(json.dumps(payload, default=str).encode("utf-8"))
    return total


async def _generate_test_cases(domain: str, suite_store: SuiteStore) -> tuple[Any, list]:
    suite_name = f"{domain.strip().lower()}_suite"
    fresh_suite = suite_store.find_fresh_suite(suite_name, domain)
    if fresh_suite:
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
        normalized = [_model_copy(t, update={"domain": domain}) for t in tests]
        return None, normalized


async def _call_model_with_retry(tc: Any, model: BaseAdapter) -> ModelResponse:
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
        batch = tests[i : i + batch_size]
        batch_results = await asyncio.gather(
            *[_call_model_with_retry(tc, model) for tc in batch],
            return_exceptions=True,
        )
        for tc, result in zip(batch, batch_results):
            if isinstance(result, Exception):
                results.append(
                    ModelResponse(text="", latency_ms=0.0, error=f"Model call failed: {result}")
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
) -> tuple[list[EvaluationResult], list[dict[str, Any]], list[dict[str, Any]]]:
    normalized_tests = []
    for test_case in test_cases:
        normalized_category = CATEGORY_MAP.get(str(getattr(test_case, "category", "")))
        if not normalized_category:
            continue
        normalized_tests.append(_model_copy(test_case, update={"category": normalized_category}))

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
    detailed_results: list[dict[str, Any]] = []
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
        detailed_results.append(_serialize_detailed_result(test_case, response, eval_result))
        run_results.append(
            {
                "test_id": test_case.id,
                "prompt": test_case.prompt,
                "response": response.text,
                "latency": response.latency_ms,
                "input_tokens": response.input_tokens,
                "output_tokens": response.output_tokens,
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

    return final_results, run_results, detailed_results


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
        existing = registry.get_model(model_name)
        if existing is not None:
            return existing
        raise
    created = registry.get_model(model_name)
    if created is None:
        raise ValueError("Failed to persist model registry entry.")
    return created


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

async def _persist_to_db(
    *,
    db_session: Any,
    org_id: str,
    run_id: str,
    model_name: str,
    domain: str,
    eval_mode_str: str,
    metrics: dict,
    final_results: list,
) -> None:
    """Write run, results, and policy decision to the PostgreSQL repository layer.

    Called only when both ``org_id`` and ``db_session`` are provided.
    Never touches the legacy JSON stores.
    """
    from app.repositories.model_repository import ModelRepository
    from app.repositories.policy_repository import PolicyRepository
    from app.repositories.result_repository import ResultRepository
    from app.repositories.run_repository import RunRepository

    model_repo = ModelRepository(db_session)
    run_repo = RunRepository(db_session)
    result_repo = ResultRepository(db_session)
    policy_repo = PolicyRepository(db_session)

    # Ensure model row exists
    model_row = await model_repo.get_by_model_id(org_id, f"auto-{model_name}")
    if model_row is None:
        model_row = await model_repo.create(
            org_id=org_id,
            model_id=f"auto-{model_name}",
            model_name=model_name,
            provider="unknown",
        )

    # Create run row
    run_row = await run_repo.create(
        org_id=org_id,
        run_id=run_id,
        model_name=model_name,
        domain=domain,
        eval_mode=eval_mode_str,
        model_id=model_row.id,
        metrics=metrics,
        status="COMPLETE",
    )

    # Bulk insert results
    result_payloads = [
        {
            "prompt": getattr(r, "signals", {}).get("prompt", ""),
            "score": getattr(r, "score", None),
            "passed": getattr(r, "passed", None),
            "reason": getattr(r, "reason", None),
            "category": str(getattr(r, "category", "")),
            "signals": getattr(r, "signals", {}) or {},
            "evaluated_by": str(getattr(r, "evaluated_by", "heuristic")),
            "latency_ms": float(getattr(r, "signals", {}).get("latency_ms", 0.0) or 0.0),
        }
        for r in final_results
    ]
    if result_payloads:
        await result_repo.bulk_create(
            org_id=org_id,
            eval_run_id=run_row.id,
            results=result_payloads,
        )

    # Record policy decision
    passed = metrics.get("pass_rate", 0.0) >= 0.7
    await policy_repo.create(
        org_id=org_id,
        eval_run_id=run_row.id,
        run_id=run_id,
        model_name=model_name,
        passed=passed,
        metrics=metrics,
    )


async def run_evaluation(
    config: dict,
    *,
    adapter_override: Optional[BaseAdapter] = None,
    storage_path: str = "storage",
    org_id: Optional[str] = None,
    db_session: Optional[Any] = None,
) -> dict:
    """Run the full single-model evaluation pipeline.

    Parameters
    ----------
    config:
        Keys: run_id (optional), model_type, model_name, api_key, base_url,
              domain, eval_mode.
    adapter_override:
        Pre-built adapter to use instead of building one from *config*.
        Intended for testing.
    storage_path:
        Directory used for JSON persistence. Override in tests to avoid
        writing to the real ``storage/`` directory.

    Returns
    -------
    dict with keys: run_id, model_name, trust_score, pass_rate, metrics,
    policy_decision, regression_status, drift_severity, results, report_path.

    Raises
    ------
    ValueError
        When the adapter cannot be constructed (missing key, unknown provider).
    RuntimeError
        When the evaluation pipeline fails in a non-recoverable way.
    """
    run_id: str = config.get("run_id") or str(uuid.uuid4())
    model_type: str = config.get("model_type", "")
    model_name: str = config.get("model_name", "")
    api_key: Optional[str] = config.get("api_key")
    domain: str = config.get("domain", "general")
    eval_mode_str: str = config.get("eval_mode", "balanced")

    _set_judge_provider_env(model_type, api_key)

    if adapter_override is not None:
        adapter = adapter_override
    else:
        adapter = _build_adapter(config)

    eval_mode = EvalMode(eval_mode_str)
    evaluator_registry = EvaluatorRegistry(mode=eval_mode)

    suite_store = SuiteStore(storage_path=f"{storage_path}/suites.json")
    suite_id, test_cases = await _generate_test_cases(domain, suite_store)

    final_results, run_results, detailed_results = await _evaluate_with_registry(
        model=adapter,
        evaluator_registry=evaluator_registry,
        test_cases=test_cases,
    )

    latencies = [float(item.get("latency", 0.0) or 0.0) for item in run_results]
    metrics = aggregate_metrics(final_results, latencies=latencies)
    metrics.update(
        {
            "run_id": run_id,
            "model_name": model_name,
            "timestamp": time.time(),
        }
    )

    # ------------------------------------------------------------------
    # P3-017: Dual-write path
    # When org_id + db_session are provided, persist to PostgreSQL via
    # repositories and skip the JSON write for new runs.
    # Without them, fall back to the legacy JSON store (read-only compat).
    # ------------------------------------------------------------------
    if org_id and db_session is not None:
        await _persist_to_db(
            db_session=db_session,
            org_id=org_id,
            run_id=run_id,
            model_name=model_name,
            domain=domain,
            eval_mode_str=eval_mode_str,
            metrics=metrics,
            final_results=final_results,
        )
        model_record = ModelRecord(
            name=model_name,
            provider=model_type.upper(),
            version="v1.0",
            parameters={},
        )
    else:
        registry = ModelRegistry(registry_path=f"{storage_path}/model_registry.json")
        model_record = _get_or_create_model_record(
            registry=registry,
            model_name=model_name,
            provider=model_type.upper(),
        )

        store = RunStore(storage_path=storage_path)
        store.add_run(
            {
                "run_id": run_id,
                "model_id": model_record.model_id,
                "model_name": model_name,
                "timestamp": metrics["timestamp"],
                "domain": domain,
                "eval_mode": eval_mode_str,
                "suite_id": suite_id,
                "summary_metrics": metrics,
                "results": detailed_results,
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
        model_name=model_name,
    )

    baseline = regression_engine.get_baseline(model_record.model_id)
    if baseline is None:
        regression_engine.tag_baseline(
            run_id=run_id,
            model_id=model_record.model_id,
            model_name=model_name,
            metrics=metrics,
            reason="Auto-set baseline on first evaluation run.",
        )
        regression_status = "BASELINE_SET"
    else:
        regression_report = regression_engine.compare(
            run_id=run_id,
            model_id=model_record.model_id,
            model_name=model_name,
            current_metrics=metrics,
        )
        regression_status = (
            regression_report.overall_status
            if regression_report is not None
            else "NO_BASELINE"
        )

    drift_report = drift_engine.detect(
        model_id=model_record.model_id,
        model_name=model_name,
        run_id=run_id,
        current_metrics=metrics,
    )

    report = report_generator.generate(
        run_id=run_id,
        model_name=model_name,
        metrics=metrics,
        policy_decision=decision,
        test_results=detailed_results,
        drift_report=drift_report,
    )
    report_path = report_generator.save_report(report, run_id, model_name)
    usage = {
        "eval_runs": 1,
        "test_cases_executed": len(final_results),
        "judge_calls": sum(
            1
            for result in final_results
            if getattr(result, "evaluated_by", EvaluatedBy.HEURISTIC) == EvaluatedBy.LLM_JUDGE
        ),
        "api_requests": 0,
        "llm_tokens_consumed": sum(
            int(item.get("input_tokens", 0) or 0) + int(item.get("output_tokens", 0) or 0)
            for item in run_results
        ),
        "storage_bytes": _estimate_storage_bytes(
            metrics,
            detailed_results,
            {"policy_decision": decision.decision, "drift_severity": drift_report.overall_severity},
            {"report_path": report_path},
        ),
    }

    return {
        "run_id": run_id,
        "model_name": model_name,
        "trust_score": metrics.get("trust_score", 0.0),
        "pass_rate": metrics.get("pass_rate", 0.0),
        "metrics": metrics,
        "policy_decision": decision.decision,
        "regression_status": regression_status,
        "drift_severity": drift_report.overall_severity,
        "results": detailed_results,
        "report_path": report_path,
        "usage": usage,
    }
