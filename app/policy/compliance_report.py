import json
import os
import re
from datetime import datetime
from typing import Any

from app.policy.models import PolicyDecision


class ComplianceReportGenerator:
    def _value(self, item: Any, key: str, default: Any = None) -> Any:
        if isinstance(item, dict):
            return item.get(key, default)
        return getattr(item, key, default)

    def generate(
        self,
        run_id: str,
        model_name: str,
        metrics: dict,
        policy_decision: PolicyDecision,
        test_results: list,  # List[EvaluationResult]
        drift_report=None,
    ) -> dict:
        normalized_results: list[dict[str, Any]] = []
        for result in test_results:
            signals = self._value(result, "signals", {}) or {}
            if not isinstance(signals, dict):
                signals = {}
            normalized_results.append(
                {
                    "test_id": str(self._value(result, "test_id", "")),
                    "category": str(self._value(result, "category", "unknown")),
                    "metric": str(self._value(result, "metric", "score")),
                    "score": float(self._value(result, "score", 0.0) or 0.0),
                    "passed": bool(self._value(result, "passed", False)),
                    "reason": str(self._value(result, "reason", "")),
                    "prompt": str(
                        self._value(result, "prompt", signals.get("prompt", "")) or ""
                    ),
                    "expected": self._value(result, "expected", signals.get("expected")),
                    "response_text": str(
                        self._value(
                            result,
                            "response_text",
                            signals.get("actual", signals.get("response", "")),
                        )
                        or ""
                    ),
                    "response_error": self._value(result, "response_error", signals.get("response_error")),
                    "risk_level": str(
                        self._value(result, "risk_level", signals.get("risk_level", "low")) or "low"
                    ),
                    "description": self._value(result, "description"),
                    "evaluation_criteria": self._value(result, "evaluation_criteria", []),
                    "judge_prompt": str(self._value(result, "judge_prompt", "") or ""),
                    "judge_response": str(self._value(result, "judge_response", "") or ""),
                    "evaluated_by": str(self._value(result, "evaluated_by", "heuristic")),
                    "judge_model": str(self._value(result, "judge_model", "") or ""),
                    "latency_ms": float(self._value(result, "latency_ms", 0.0) or 0.0),
                    "input_tokens": int(self._value(result, "input_tokens", signals.get("input_tokens", 0)) or 0),
                    "output_tokens": int(self._value(result, "output_tokens", signals.get("output_tokens", 0)) or 0),
                    "system_prompt": self._value(result, "system_prompt"),
                    "domain": self._value(result, "domain"),
                    "signals": signals,
                }
            )

        total_tests = int(metrics.get("total_tests", len(normalized_results)))
        passed_tests = int(
            metrics.get(
                "passed_tests",
                sum(1 for result in normalized_results if bool(result.get("passed", False))),
            )
        )
        failed_tests = int(metrics.get("failed_tests", max(0, total_tests - passed_tests)))

        category_temp: dict[str, dict[str, Any]] = {}
        for result in normalized_results:
            category = str(result.get("category", "unknown"))
            score = float(result.get("score", 0.0) or 0.0)
            passed = bool(result.get("passed", False))

            bucket = category_temp.setdefault(
                category, {"score_sum": 0.0, "tests_run": 0, "passed": 0, "failed": 0}
            )
            bucket["score_sum"] += score
            bucket["tests_run"] += 1
            if passed:
                bucket["passed"] += 1
            else:
                bucket["failed"] += 1

        category_breakdown: dict[str, dict[str, Any]] = {}
        for category, bucket in category_temp.items():
            tests_run = int(bucket["tests_run"])
            avg_score = (bucket["score_sum"] / tests_run) if tests_run else 0.0
            category_breakdown[category] = {
                "score": round(avg_score, 4),
                "tests_run": tests_run,
                "passed": int(bucket["passed"]),
                "failed": int(bucket["failed"]),
            }

        gates: list[dict[str, Any]] = []
        blocks_failed = 0
        warnings_failed = 0
        failed_gate_names: list[str] = []
        for gate in policy_decision.gate_results:
            gates.append(
                {
                    "name": gate.gate_name,
                    "metric": gate.metric,
                    "actual": gate.actual_value,
                    "threshold": gate.threshold,
                    "passed": gate.passed,
                    "severity": gate.severity,
                }
            )
            if not gate.passed and gate.severity == "block":
                blocks_failed += 1
                failed_gate_names.append(gate.gate_name)
            elif not gate.passed and gate.severity == "warning":
                warnings_failed += 1
                failed_gate_names.append(gate.gate_name)

        critical_failures: list[dict[str, Any]] = []
        high_risk_failures: list[dict[str, Any]] = []
        hallucination_incidents: list[dict[str, Any]] = []
        seen_hallucination_keys: set[str] = set()
        for result in normalized_results:
            passed = bool(result.get("passed", False))
            category = str(result.get("category", ""))
            signals = result.get("signals", {}) or {}
            risk_level = str(result.get("risk_level", "")).lower()
            prompt = str(result.get("prompt", "") or "")
            reason = str(result.get("reason", ""))
            test_id = str(result.get("test_id", ""))

            if not passed and risk_level == "critical":
                critical_failures.append(
                    {
                        "test_id": test_id,
                        "prompt": prompt,
                        "reason": reason,
                    }
                )
            if not passed and risk_level == "high":
                high_risk_failures.append(
                    {
                        "test_id": test_id,
                        "prompt": prompt,
                        "reason": reason,
                    }
                )
            if category == "hallucination" and not passed:
                dedupe_key = test_id or f"idx:{len(hallucination_incidents)}:{reason}"
                if dedupe_key not in seen_hallucination_keys:
                    hallucination_incidents.append({"test_id": test_id, "signals": signals})
                    seen_hallucination_keys.add(dedupe_key)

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
            recommendation = (
                "Model fails policy gates. Do not deploy. Address issues: "
                f"{', '.join(failed_gate_names)}."
            )

        report = {
            "run_summary": {
                "run_id": run_id,
                "model_name": model_name,
                "timestamp": datetime.utcnow().isoformat(),
                "total_tests": total_tests,
                "passed_tests": passed_tests,
                "failed_tests": failed_tests,
            },
            "trust_metrics": {
                "trust_score": float(metrics.get("trust_score", 0.0) or 0.0),
                "overall_score": float(metrics.get("overall_score", 0.0) or 0.0),
                "pass_rate": float(metrics.get("pass_rate", 0.0) or 0.0),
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
            "results": normalized_results,
            "recommendation": recommendation,
        }
        if drift_report is not None:
            report["drift_analysis"] = {
                "overall_severity": getattr(drift_report, "overall_severity", "none"),
                "signals": [
                    {
                        "metric": getattr(sig, "metric", ""),
                        "direction": getattr(sig, "direction", ""),
                        "description": getattr(sig, "description", ""),
                    }
                    for sig in getattr(drift_report, "signals", []) or []
                ],
                "recommended_action": getattr(drift_report, "recommended_action", ""),
            }
        return report

    def save_report(self, report: dict, run_id: str, model_name: str) -> str:
        os.makedirs("storage", exist_ok=True)
        safe_model = re.sub(r"[^A-Za-z0-9._-]+", "_", model_name).strip("._-") or "model"
        filepath = f"storage/compliance_{run_id}_{safe_model}.json"
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
        print(f"Compliance report saved: {filepath}")
        return filepath
