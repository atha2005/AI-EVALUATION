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
from app.comparison.model_comparison import ModelComparison
from app.comparison.leaderboard import Leaderboard

from app.core.logger import get_logger
from app.core.schemas import ModelRecord, EvaluationResult
from app.metrics.aggregator import aggregate_metrics

logger = get_logger()
load_dotenv()
EVAL_MODE = EvalMode.BALANCED
DOMAIN = "general"  # change to 'medical', 'legal', 'financial', etc.
USE_AI_GENERATOR = True  # set False to use old template generators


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

    responses = await asyncio.gather(*[model.call(test.prompt) for test in normalized_tests])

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
            result.copy(
                update={
                    "test_id": test.id,
                    "category": test.category,
                }
            )
        )

    llm_count = sum(1 for r in final_results if str(r.evaluated_by) == "llm_judge")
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
    suite = None
    if USE_AI_GENERATOR:
        ai_gen = AITestGenerator()
        suite = await ai_gen.generate_domain_suite(DOMAIN)
        test_cases = suite.test_cases
        print(f"AI generated {len(test_cases)} tests for domain: {DOMAIN}")
    else:
        adaptive_generator = AdaptiveTestGenerator()
        test_cases = adaptive_generator.generate()

    suite_store = SuiteStore()
    if USE_AI_GENERATOR and suite is not None:
        suite_store.save_suite(suite)
        suite_store.lock_suite(suite.id)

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
                "results": [r.dict() for r in final_results],
            }
        )
        
        logger.info(f"Evaluation run stored: {run_id}")
        logger.info(f"Summary Metrics for {model_name}:\n{json.dumps(summary_metrics, indent=2)}")
    
    # -----------------------------------------------------
    # 6. Governance & Compliance Reporting
    # -----------------------------------------------------
    policy_engine = PolicyEngine()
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
        report = report_gen.generate(
            run_id=run_id,
            model_name=model.name,
            metrics=metrics,
            policy_decision=decision,
            test_results=results,
        )
        report_path = report_gen.save_report(report, run_id)

        print("\n=== RUN COMPLETE ===")
        print(f"Run ID:       {run_id}")
        print(f"Model:        {model.name}")
        print(f"Trust Score:  {metrics['trust_score']}")
        print(f"Decision:     {decision.decision}")
        print(f"Report:       {report_path}")


if __name__ == "__main__":
    asyncio.run(main())
