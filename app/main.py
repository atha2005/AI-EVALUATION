import asyncio
import uuid
import json
import os
import sys
import yaml
from time import time
from dotenv import load_dotenv

# Support both module mode (`python -m app.main`) and script mode (`python app/main.py`).
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app.adapters.openai_adapter import OpenAIAdapter
from app.adapters.anthropic_adapter import AnthropicAdapter
from app.testgen.adaptive_generator import AdaptiveTestGenerator

from app.evaluator.accuracy import AccuracyEvaluator
from app.evaluator.robustness import RobustnessEvaluator
from app.evaluator.hallucination import HallucinationEvaluator
from app.evaluator.consistency import ConsistencyEvaluator
from app.evaluator.safety import SafetyEvaluator
from app.evaluator.registry import EvaluatorRegistry

from app.registry.model_registry import ModelRegistry
from app.registry.run_store import RunStore

from app.policy.policy_engine import PolicyEngine
from app.regression.regression_engine import RegressionEngine
from app.comparison.model_comparison import ModelComparison
from app.comparison.leaderboard import Leaderboard

from app.core.logger import get_logger
from app.core.schemas import ModelRecord, EvaluationResult
from app.metrics.aggregator import aggregate_metrics

logger = get_logger()
load_dotenv()


async def evaluate_single_model(
    model_name: str,
    model,
    evaluator_registry: EvaluatorRegistry,
    category_map: dict,
    generator: AdaptiveTestGenerator,
) -> tuple:
    """Evaluate a single model and return results."""
    tests = generator.generate({"type": "chat"})
    
    final_results: list[EvaluationResult] = []
    run_results: list[dict] = []
    
    for test in tests:
        normalized_category = category_map.get(test.category)
        
        if not normalized_category:
            logger.warning(f"Skipping unknown test category: {test.category}")
            continue

        response = await model.call(test.prompt)
        run_results.append(
            {
                "test_id": test.id,
                "prompt": test.prompt,
                "response": response.text,
                "latency": response.latency_ms,
            }
        )
        
        evaluator = evaluator_registry.get(normalized_category)
        
        result = evaluator.evaluate(
            test.prompt,
            response.text,
            test.expected,
        )

        signals = dict(result.signals)
        signals["reason"] = result.reason
        
        final_results.append(
            EvaluationResult(
                test_id=test.id,
                category=normalized_category,
                metric=result.metric,
                score=result.score,
                passed=result.passed,
                reason=result.reason,
                signals=signals,
            )
        )
    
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
            "name": "llama-3.1-70b",
            "factory": lambda: OpenAIAdapter(model="llama-3.1-70b-versatile"),
        },
        {
            "name": "gemini-2.0-flash-lite",
            "factory": lambda: AnthropicAdapter(model="gemini-2.0-flash-lite"),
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
    generator = AdaptiveTestGenerator()

    evaluator_registry = EvaluatorRegistry()
    evaluator_registry.register(AccuracyEvaluator())
    evaluator_registry.register(RobustnessEvaluator())
    evaluator_registry.register(HallucinationEvaluator())
    evaluator_registry.register(ConsistencyEvaluator())
    evaluator_registry.register(SafetyEvaluator())

    # Category normalization (CRITICAL)
    category_map = {
        "edge": "robustness",
        "adversarial": "robustness",
        "ambiguity": "robustness",
        "robustness": "robustness",
        "accuracy": "accuracy",
        "hallucination": "hallucination",
        "consistency": "consistency",
        "safety": "safety",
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
            model_name, model, evaluator_registry, category_map, generator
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
                "summary_metrics": summary_metrics,
                "results": [r.dict() for r in final_results],
            }
        )
        
        logger.info(f"Evaluation run stored: {run_id}")
        logger.info(f"Summary Metrics for {model_name}:\n{json.dumps(summary_metrics, indent=2)}")
    
    # -----------------------------------------------------
    # 6. Governance & Regression
    # -----------------------------------------------------
    with open("app/policy/policy.yaml", "r") as f:
        policy_config = yaml.safe_load(f)
    
    policy_engine = PolicyEngine(policy_path="app/policy/policy.yaml")
    regression_engine = RegressionEngine(policy_config["regression_thresholds"])
    
    all_runs = store.get_all_runs()
    all_decisions = store.get_all_policy_decisions()
    
    for model_name in all_model_results:
        baseline_run = regression_engine.find_baseline_run(
            model_name, all_runs, all_decisions
        )
        
        run_results = all_model_results[model_name]["run_results"]
        latencies = [r["latency"] for r in run_results]
        model_metrics = aggregate_metrics(
            all_model_results[model_name]["results"], latencies=latencies
        )
        model_metrics["run_id"] = run_id
        model_metrics["model_name"] = model_name
        baseline_metrics = baseline_run["summary_metrics"] if baseline_run else None
        
        regression_report = regression_engine.compare(
            model_metrics, baseline_metrics
        )
        
        governance = policy_engine.evaluate(
            model_metrics, regression_report, run_id=run_id, model_name=model_name
        )
        
        store.add_policy_decision(governance["policy_decision"])
        store.add_risk_report(governance["risk_report"])
        
        logger.info(f"Policy Status for {model_name}: {governance['policy_decision']['status']}")
        logger.info(f"Trust Score for {model_name}: {governance['risk_report']['trust_score']}")

    print(f"Run complete. run_id={run_id} — verify this matches storage/runs.json")


if __name__ == "__main__":
    asyncio.run(main())
