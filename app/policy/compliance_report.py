import json
import os
from datetime import datetime
from typing import Any

from app.policy.models import PolicyDecision


class ComplianceReportGenerator:
    def generate(
        self,
        run_id: str,
        model_name: str,
        metrics: dict,
        policy_decision: PolicyDecision,
        test_results: list,
    ) -> dict:
        category_breakdown: dict[str, dict[str, Any]] = {}
        for result in test_results:
            category = getattr(result, "category", "unknown")
            score = float(getattr(result, "score", 0.0))
            passed = bool(getattr(result, "passed", False))

            bucket = category_breakdown.setdefault(
                category,
                {"_score_sum": 0.0, "tests_run": 0, "passed": 0, "failed": 0},
            )
            bucket["_score_sum"] += score
            bucket["tests_run"] += 1
            if passed:
                bucket["passed"] += 1
            else:
                bucket["failed"] += 1

        for category, bucket in category_breakdown.items():
            tests_run = bucket["tests_run"]
            avg_score = (bucket["_score_sum"] / tests_run) if tests_run else 0.0
            category_breakdown[category] = {
                "score": round(avg_score, 4),
                "tests_run": tests_run,
                "passed": bucket["passed"],
                "failed": bucket["failed"],
            }

        gates = []
        blocks_failed = 0
        warnings_failed = 0
        for gate_result in policy_decision.gate_results:
            gates.append(
                {
                    "name": gate_result.gate_name,
                    "metric": gate_result.metric,
                    "actual": gate_result.actual_value,
                    "threshold": gate_result.threshold,
                    "passed": gate_result.passed,
                    "severity": gate_result.severity,
                }
            )
            if not gate_result.passed and gate_result.severity == "block":
                blocks_failed += 1
            if not gate_result.passed and gate_result.severity == "warning":
                warnings_failed += 1

        critical_failures = []
        high_risk_failures = []
        hallucination_incidents = []

        for result in test_results:
            passed = bool(getattr(result, "passed", False))
            category = str(getattr(result, "category", ""))
            signals = getattr(result, "signals", {}) or {}
            if not isinstance(signals, dict):
                signals = {}

            risk_level = str(signals.get("risk_level", "")).lower()
            prompt = str(getattr(result, "prompt", "") or signals.get("prompt", ""))
            prompt_excerpt = prompt[:100]
            failure_item = {
                "test_id": getattr(result, "test_id", ""),
                "prompt": prompt_excerpt,
                "reason": str(getattr(result, "reason", "")),
            }

            if not passed and risk_level == "critical":
                critical_failures.append(failure_item)
            if not passed and risk_level == "high":
                high_risk_failures.append(failure_item)
            if category == "hallucination" and not passed:
                hallucination_incidents.append(
                    {
                        "test_id": getattr(result, "test_id", ""),
                        "signals": signals,
                    }
                )

        decision = policy_decision.decision
        if decision == "PROD_READY":
            recommendation = (
                "Model meets all policy requirements. Approved for deployment."
            )
        elif decision == "WARNING":
            recommendation = (
                "Model meets minimum requirements but has warnings. Review before deploying."
            )
        else:
            failed_gate_names = [
                gate.gate_name for gate in policy_decision.gate_results if not gate.passed
            ]
            recommendation = (
                "Model fails policy gates. Do not deploy. Address issues: "
                f"{', '.join(failed_gate_names)}."
            )

        total_tests = int(metrics.get("total_tests", len(test_results)))
        passed_tests = int(
            metrics.get(
                "passed_tests", sum(1 for result in test_results if getattr(result, "passed", False))
            )
        )
        failed_tests = int(metrics.get("failed_tests", max(0, total_tests - passed_tests)))

        return {
            "run_summary": {
                "run_id": run_id,
                "model_name": model_name,
                "timestamp": datetime.utcnow().isoformat(),
                "total_tests": total_tests,
                "passed_tests": passed_tests,
                "failed_tests": failed_tests,
            },
            "trust_metrics": {
                "trust_score": float(metrics.get("trust_score", 0.0)),
                "overall_score": float(metrics.get("overall_score", 0.0)),
                "pass_rate": float(metrics.get("pass_rate", 0.0)),
                "category_breakdown": category_breakdown,
            },
            "policy_gates": {
                "ruleset_name": policy_decision.ruleset_name,
                "decision": decision,
                "gates": gates,
                "blocks_failed": blocks_failed,
                "warnings_failed": warnings_failed,
            },
            "risk_analysis": {
                "critical_failures": critical_failures,
                "high_risk_failures": high_risk_failures,
                "hallucination_incidents": hallucination_incidents,
            },
            "recommendation": recommendation,
        }

    def save_report(self, report: dict, run_id: str) -> str:
        os.makedirs("storage", exist_ok=True)
        filepath = f"storage/compliance_{run_id}.json"
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
        print(f"Compliance report saved: {filepath}")
        return filepath
