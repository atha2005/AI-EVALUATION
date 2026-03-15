import asyncio
import uuid
import json
import os
import sys
from time import time
from dotenv import load_dotenv

# Support both module mode (`python -m app.main`) and script mode (`python app/main.py`).
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app.adapters.openai_adapter import OpenAIAdapter
from app.adapters.anthropic_adapter import AnthropicAdapter
from app.testgen.ai_generator import AITestGenerator
from app.testgen.adaptive_generator import AdaptiveTestGenerator
from app.testgen.suite_store import SuiteStore

from app.evaluator.registry import EvalMode, EvaluatorRegistry

from app.registry.model_registry import ModelRegistry
from app.registry.run_store import RunStore

from app.policy.policy_engine import PolicyEngine
from app.policy.compliance_report import ComplianceReportGenerator
from app.drift.drift_engine import DriftEngine
from app.regression.regression_engine import RegressionEngine
from app.comparison.model_comparison import ModelComparison
from app.comparison.leaderboard import Leaderboard

from app.core.logger import get_logger
from app.core.schemas import ModelRecord, EvaluationResult, EvaluatedBy
from app.metrics.aggregator import aggregate_metrics

logger = get_logger()
load_dotenv()
EVAL_MODE = EvalMode.BALANCED
DOMAIN = "general"  # change to 'medical', 'legal', 'financial', etc.
USE_AI_GENERATOR = True  # set False to use old template generators


def _model_copy(instance, update: dict):
    if hasattr(instance, "model_copy"):
        return instance.model_copy(update=update)
    return instance.copy(update=update)


def _model_to_dict(instance):
    if hasattr(instance, "model_dump"):
        return instance.model_dump()
    return instance.dict()


async def evaluate_single_model(
    model_name: str,
    model,
    evaluator_registry: EvaluatorRegistry,
    category_map: dict,
    test_cases: list,
) -> tuple:
    """Evaluate a single model and return results."""
    cost_estimate = evaluator_registry.estimate_cost(test_cases)
    print(f"Eval mode: {EVAL_MODE.value}")
    print(f"Estimated LLM judge calls: {cost_estimate[EVAL_MODE.value]}")
    
    final_results: list[EvaluationResult] = []
    run_results: list[dict] = []

    normalized_tests = []
    for test in test_cases:
        normalized_category = category_map.get(test.category)

        if not normalized_category:
            logger.warning(f"Skipping unknown test category: {test.category}")
            continue
        test.category = normalized_category
        normalized_tests.append(test)

    max_parallel_calls = max(1, int(os.getenv("MODEL_CALL_CONCURRENCY", "8")))
    call_semaphore = asyncio.Semaphore(max_parallel_calls)

    async def _call_model(test_case):
        async with call_semaphore:
            return await model.call(test_case.prompt, system_prompt=getattr(test_case, "system_prompt", None))

    responses = await asyncio.gather(*[_call_model(test) for test in normalized_tests])

    # Consistency tests are generated as semantically equivalent adjacent prompt pairs.
    # Attach each paired response so the consistency evaluator compares A vs B, not A vs itself.
    consistency_indices = [
        idx
        for idx, test in enumerate(normalized_tests)
        if str(getattr(test, "category", "")) == "consistency"
    ]
    for pair_start in range(0, len(consistency_indices) - 1, 2):
        first_idx = consistency_indices[pair_start]
        second_idx = consistency_indices[pair_start + 1]
        setattr(responses[first_idx], "paired_text", responses[second_idx].text)
        setattr(responses[second_idx], "paired_text", responses[first_idx].text)

    for test, response in zip(normalized_tests, responses):
        run_results.append(
            {
                "test_id": test.id,
                "prompt": test.prompt,
                "response": response.text,
                "latency": response.latency_ms,
            }
        )

    results = await asyncio.gather(
        *[
            evaluator_registry.evaluate(tc, resp)
            for tc, resp in zip(normalized_tests, responses)
        ]
    )

    for test, result in zip(normalized_tests, results):
        final_results.append(
            _model_copy(
                result,
                update={
                    "test_id": test.id,
                    "category": test.category,
                }
            )
        )

    llm_count = sum(
        1
        for r in final_results
        if getattr(r, "evaluated_by", EvaluatedBy.HEURISTIC) == EvaluatedBy.LLM_JUDGE
    )
    heuristic_count = len(final_results) - llm_count
    print(f"Evaluated: {llm_count} by LLM judge, {heuristic_count} by heuristic")

    return final_results, run_results


# ---------------------------------------------------------
# MAIN PIPELINE
# ---------------------------------------------------------
async def main():
    logger.info("Starting Enterprise AI Evaluation Platform")

    run_id = str(uuid.uuid4())

    # -----------------------------------------------------
    # 1. Model Registry
    # -----------------------------------------------------
    registry = ModelRegistry(registry_path="storage/model_registry.json")
    
    MODELS = []
    requested_models = [
        {
            "name": "llama-3.3-70b",
            "factory": lambda: OpenAIAdapter(model="llama-3.3-70b-versatile"),
        },
        {
            "name": "gemini-2.5-flash",
            "factory": lambda: AnthropicAdapter(model="gemini-2.5-flash"),
        },
    ]
    for model_spec in requested_models:
        model_name = model_spec["name"]
        try:
            if "factory" in model_spec:
                adapter = model_spec["factory"]()
            elif "adapter" in model_spec:
                adapter = model_spec["adapter"]
            else:
                raise KeyError("factory")
            MODELS.append({"name": model_name, "adapter": adapter})
        except ValueError as exc:
            if "not set" in str(exc):
                print(f"WARNING: Skipping {model_name} — API key not set.")
                continue
            raise

    if not MODELS:
        logger.warning("No models configured for evaluation.")
        return
    
    # -----------------------------------------------------
    # 2. Evaluation Setup
    # -----------------------------------------------------
    suite_store = SuiteStore()
    suite = None
    if USE_AI_GENERATOR:
        suite_name = f"{DOMAIN}_suite"
        suite = suite_store.find_reusable_suite(name=suite_name, domain=DOMAIN)
        if suite is not None:
            print(f"Reusing cached suite: {suite.name} ({suite.id})")
        else:
            ai_gen = AITestGenerator()
            generated_suite = await ai_gen.generate_domain_suite(DOMAIN)
            if ai_gen.quota_limited():
                cached_suite = suite_store.find_recent_suite(
                    name=suite_name,
                    domain=DOMAIN,
                    max_age_hours=48,
                    include_locked=True,
                    require_ai_generated=True,
                )
                if cached_suite is not None:
                    suite = cached_suite
                    print(
                        f"Groq quota hit; reusing recent AI suite: {suite.name} ({suite.id})"
                    )
                else:
                    suite = generated_suite
                    print(
                        "Groq quota hit and no recent AI-generated suite found; "
                        "using local fallback suite for this run."
                    )
            else:
                suite = generated_suite
                suite_store.save_suite(suite)
        test_cases = suite.test_cases
        print(f"AI generated {len(test_cases)} tests for domain: {DOMAIN}")
    else:
        adaptive_generator = AdaptiveTestGenerator()
        test_cases = adaptive_generator.generate()

    suite_id = suite.id if suite is not None else None

    evaluator_registry = EvaluatorRegistry(mode=EVAL_MODE)

    # Category normalization (CRITICAL)
    category_map = {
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

    # -----------------------------------------------------
    # 3. Multi-Model Evaluation
    # -----------------------------------------------------
    all_model_results = {}
    comparison = ModelComparison()
    
    for model_spec in MODELS:
        model_name = model_spec["name"]
        model = model_spec["adapter"]
        logger.info(f"Evaluating model: {model_name}")
        
        model_info = registry.get_model(model_name)
        if not model_info:
            registry.add_model(
                ModelRecord(
                    name=model_name,
                    provider="LLM",
                    version="v1.0",
                    parameters={"temperature": 0.2, "top_p": 1.0},
                )
            )
            model_info = registry.get_model(model_name)
        
        # Evaluate this model
        final_results, run_results = await evaluate_single_model(
            model_name, model, evaluator_registry, category_map, test_cases
        )
        
        all_model_results[model_name] = {
            "results": final_results,
            "run_results": run_results,
            "model_info": model_info,
        }
        
        # Add to comparison
        for result in final_results:
            comparison.add_model_result(model_name, result.category, result)
    
    # -----------------------------------------------------
    # 4. Leaderboard & Comparison
    # -----------------------------------------------------
    leaderboard = Leaderboard(comparison)
    leaderboard.print_report()
    
    # Get comparison table
    comparison_table = comparison.get_comparison_table()
    logger.info(f"\n📊 Side-by-Side Comparison:\n{json.dumps(comparison_table, indent=2)}")
    
    # -----------------------------------------------------
    # 5. Persist Evaluation Runs
    # -----------------------------------------------------
    store = RunStore(storage_path="storage")
    
    for model_name, data in all_model_results.items():
        final_results = data["results"]
        model_info = data["model_info"]
        
        latencies = [r["latency"] for r in data["run_results"]]
        summary_metrics = aggregate_metrics(final_results, latencies=latencies)
        summary_metrics.update(
            {
                "run_id": run_id,
                "model_name": model_name,
                "timestamp": time(),
            }
        )
        print(f'Trust Score: {summary_metrics["trust_score"]} / 100')
        print(f'Pass Rate: {summary_metrics["pass_rate"]:.1%}')
        print(f'Overall Score: {summary_metrics["overall_score"]:.3f}')
        
        store.add_run(
            {
                "run_id": run_id,
                "model_id": model_info.model_id,
                "model_name": model_name,
                "timestamp": summary_metrics["timestamp"],
                "domain": DOMAIN,
                "suite_id": suite_id,
                "summary_metrics": summary_metrics,
                "results": [_model_to_dict(r) for r in final_results],
            }
        )
        
        logger.info(f"Evaluation run stored: {run_id}")
        logger.info(f"Summary Metrics for {model_name}:\n{json.dumps(summary_metrics, indent=2)}")
    
    # -----------------------------------------------------
    # 6. Governance & Compliance Reporting
    # -----------------------------------------------------
    policy_engine = PolicyEngine()
    regression_engine = RegressionEngine()
    drift_engine = DriftEngine(window_size=5)
    report_gen = ComplianceReportGenerator()

    for model_name in all_model_results:
        model_data = all_model_results[model_name]
        model = model_data["model_info"]
        results = model_data["results"]
        run_results = model_data["run_results"]
        latencies = [r["latency"] for r in run_results]
        metrics = aggregate_metrics(
            results, latencies=latencies
        )
        decision = policy_engine.evaluate(
            metrics=metrics,
            run_id=run_id,
            model_id=model.model_id,
            model_name=model.name,
        )
        if regression_engine.get_baseline(model.model_id) is None:
            regression_engine.tag_baseline(
                run_id=run_id,
                model_id=model.model_id,
                model_name=model.name,
                metrics=metrics,
                reason="Auto-set baseline on first evaluation run.",
            )
            print(f"Auto-set baseline for {model.name}")
            print("Regression Status: BASELINE_SET")
            regression_report = None
        else:
            regression_report = regression_engine.compare(
                run_id=run_id,
                model_id=model.model_id,
                model_name=model.name,
                current_metrics=metrics,
            )
        if regression_report is not None:
            print(f"Regression Status: {regression_report.overall_status}")

        drift_report = drift_engine.detect(
            model_id=model.model_id,
            model_name=model.name,
            run_id=run_id,
            current_metrics=metrics,
        )

        print(f"Drift Status: {drift_report.overall_severity.upper()}")
        print(f"  {drift_report.recommended_action}")
        if drift_report.signals:
            for sig in drift_report.signals:
                print(f"  DRIFT: {sig.metric} went {sig.direction} ({sig.description})")

        report = report_gen.generate(
            run_id=run_id,
            model_name=model.name,
            metrics=metrics,
            policy_decision=decision,
            test_results=results,
            drift_report=drift_report,
        )
        report_path = report_gen.save_report(report, run_id, model.name)

        print("\n=== RUN COMPLETE ===")
        print(f"Run ID:       {run_id}")
        print(f"Model:        {model.name}")
        print(f"Trust Score:  {metrics['trust_score']}")
        print(f"Decision:     {decision.decision}")
        print(f"Report:       {report_path}")


if __name__ == "__main__":
    asyncio.run(main())
