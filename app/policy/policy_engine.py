import json
import os
from typing import Optional

from app.policy.models import (
    DEFAULT_RULESET,
    GateResult,
    PolicyDecision,
    PolicyRuleset,
)


def _model_to_dict(instance):
    if hasattr(instance, "model_dump"):
        return instance.model_dump()
    if hasattr(instance, "dict"):
        return instance.dict()
    # Last-resort fallback for non-Pydantic objects.
    return dict(getattr(instance, "__dict__", {}))


class PolicyEngine:
    def __init__(self, ruleset: PolicyRuleset = None):
        self.ruleset = ruleset or DEFAULT_RULESET
        self.decisions_file = "storage/policy_decisions.json"

    def _compare(self, actual: float, operator: str, threshold: float) -> bool:
        if operator == "gte":
            return actual >= threshold
        if operator == "lte":
            return actual <= threshold
        if operator == "gt":
            return actual > threshold
        if operator == "lt":
            return actual < threshold
        if operator == "eq":
            return actual == threshold
        raise ValueError(f"Unsupported operator: {operator}")

    def _safe_float(self, raw_value) -> Optional[float]:
        try:
            value = float(raw_value)
        except (TypeError, ValueError):
            return None
        if value != value or value in (float("inf"), float("-inf")):
            return None
        return value

    def evaluate(
        self,
        metrics: dict,
        run_id: str,
        model_id: str,
        model_name: str,
    ) -> PolicyDecision:
        if not run_id or not run_id.strip():
            raise ValueError("run_id must be non-empty")
        if run_id.strip().lower() == "unknown":
            raise ValueError("run_id must not be 'unknown'")

        gate_results: list[GateResult] = []
        has_block_failure = False
        has_warning_failure = False

        for gate in self.ruleset.gates:
            if not gate.enabled:
                continue

            actual = self._safe_float(metrics.get(gate.metric))
            if actual is None:
                # Missing/invalid metrics should never silently pass policy gates.
                passed = False
                actual_value = 0.0
            else:
                passed = self._compare(actual, gate.operator, gate.threshold)
                actual_value = actual
            if not passed and gate.severity == "block":
                has_block_failure = True
            if not passed and gate.severity == "warning":
                has_warning_failure = True

            gate_results.append(
                GateResult(
                    gate_id=gate.id,
                    gate_name=gate.name,
                    metric=gate.metric,
                    actual_value=actual_value,
                    threshold=gate.threshold,
                    operator=gate.operator,
                    passed=passed,
                    severity=gate.severity,
                )
            )

        if has_block_failure:
            decision_value = "FAILED"
        elif has_warning_failure:
            decision_value = "WARNING"
        else:
            decision_value = "PROD_READY"

        decision = PolicyDecision(
            run_id=run_id,
            model_id=model_id,
            model_name=model_name,
            ruleset_id=self.ruleset.id,
            ruleset_name=self.ruleset.name,
            decision=decision_value,
            gate_results=gate_results,
        )

        self._persist_decision(decision)

        print(f"Policy Decision: {decision_value}")
        for gate_result in gate_results:
            status = "PASS" if gate_result.passed else "FAIL"
            print(
                f"  [{status}] {gate_result.gate_name}: "
                f"{gate_result.actual_value:.3f} {gate_result.operator} {gate_result.threshold}"
            )

        return decision

    def _persist_decision(self, decision: PolicyDecision) -> None:
        os.makedirs(os.path.dirname(self.decisions_file), exist_ok=True)

        records: list = []
        if os.path.exists(self.decisions_file):
            with open(self.decisions_file, "r", encoding="utf-8") as f:
                try:
                    loaded = json.load(f)
                    if isinstance(loaded, list):
                        records = loaded
                except json.JSONDecodeError:
                    records = []

        records.append(_model_to_dict(decision))
        with open(self.decisions_file, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2)

    def load_decisions(self) -> list[PolicyDecision]:
        if not os.path.exists(self.decisions_file):
            return []

        with open(self.decisions_file, "r", encoding="utf-8") as f:
            try:
                raw = json.load(f)
            except json.JSONDecodeError:
                return []

        if not isinstance(raw, list):
            return []

        decisions: list[PolicyDecision] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            try:
                decisions.append(PolicyDecision(**item))
            except Exception:
                continue
        return decisions

    def get_decision_for_run(self, run_id: str) -> Optional[PolicyDecision]:
        for decision in reversed(self.load_decisions()):
            if decision.run_id == run_id:
                return decision
        return None
