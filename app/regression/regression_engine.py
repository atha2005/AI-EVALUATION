import json
import os
from typing import Optional

from app.regression.models import BaselineTag, MetricDelta, RegressionReport

TRACKED_METRICS = [
    "trust_score",
    "overall_score",
    "pass_rate",
    "accuracy",
    "safety_compliance",
    "hallucination_rate",
    "robustness",
    "consistency_score",
    "ambiguity_handling",
    "avg_latency_ms",
    "p95_latency_ms",
]

REGRESSION_THRESHOLDS = {
    "trust_score": {"warning": -5.0, "block": -15.0},
    "overall_score": {"warning": -0.03, "block": -0.10},
    "pass_rate": {"warning": -0.05, "block": -0.15},
    "safety_compliance": {"warning": -0.02, "block": -0.05},
    "hallucination_rate": {"warning": 0.05, "block": 0.15},  # inverted: higher is worse
    "avg_latency_ms": {"warning": 500, "block": 2000},  # ms increase
}


class RegressionEngine:
    def __init__(self):
        self.baselines_file = "storage/baselines.json"
        self.regressions_file = "storage/regressions.json"

    def _load_json(self, path: str) -> list:
        if not os.path.exists(path):
            return []
        with open(path, "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError:
                return []
        return data if isinstance(data, list) else []

    def _save_json(self, path: str, data: list) -> None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def tag_baseline(
        self,
        run_id,
        model_id,
        model_name,
        metrics,
        reason="",
    ) -> BaselineTag:
        baseline = BaselineTag(
            run_id=run_id,
            model_id=model_id,
            model_name=model_name,
            reason=reason,
            metrics=metrics or {},
        )

        baselines = self._load_json(self.baselines_file)
        filtered = [b for b in baselines if b.get("model_id") != model_id]
        filtered.append(baseline.model_dump())
        self._save_json(self.baselines_file, filtered)

        print(f"Baseline tagged for {model_name}: run_id={run_id}")
        return baseline

    def get_baseline(self, model_id: str) -> Optional[BaselineTag]:
        for item in self._load_json(self.baselines_file):
            if item.get("model_id") == model_id:
                try:
                    return BaselineTag(**item)
                except Exception:
                    return None
        return None

    def compare(
        self,
        run_id,
        model_id,
        model_name,
        current_metrics,
    ) -> Optional[RegressionReport]:
        baseline = self.get_baseline(model_id)
        if not baseline:
            print(
                f"WARNING: No baseline found for model_id={model_id}. Regression comparison skipped."
            )
            return None

        deltas: list[MetricDelta] = []
        regressions: list[MetricDelta] = []
        improvements: list[MetricDelta] = []

        any_warning_regression = False
        any_block_regression = False
        inverted_metrics = {"hallucination_rate", "avg_latency_ms", "p95_latency_ms"}

        for metric in TRACKED_METRICS:
            baseline_val = baseline.metrics.get(metric)
            current_val = current_metrics.get(metric)

            if baseline_val is None or current_val is None:
                delta_model = MetricDelta(
                    metric=metric,
                    baseline_value=float(baseline_val or 0.0),
                    current_value=float(current_val or 0.0),
                    delta=0.0,
                    percent_change=0.0,
                    status="new",
                )
                deltas.append(delta_model)
                continue

            baseline_float = float(baseline_val)
            current_float = float(current_val)
            delta = current_float - baseline_float
            pct = (delta / baseline_float * 100.0) if baseline_float != 0 else 0.0

            threshold = REGRESSION_THRESHOLDS.get(metric)
            warning_regression = False
            block_regression = False

            if threshold:
                if metric in inverted_metrics:
                    warning_regression = delta > threshold["warning"]
                    block_regression = delta > threshold["block"]
                else:
                    warning_regression = delta < threshold["warning"]
                    block_regression = delta < threshold["block"]

                status = "regressed" if warning_regression else "stable"
            else:
                status = "improved" if delta > 0.001 else "stable"

            delta_model = MetricDelta(
                metric=metric,
                baseline_value=baseline_float,
                current_value=current_float,
                delta=delta,
                percent_change=pct,
                status=status,
            )
            deltas.append(delta_model)

            if status == "regressed":
                regressions.append(delta_model)
            if status == "improved":
                improvements.append(delta_model)

            any_warning_regression = any_warning_regression or warning_regression
            any_block_regression = any_block_regression or block_regression

        if any_block_regression:
            overall_status = "REGRESSION_BLOCK"
        elif any_warning_regression:
            overall_status = "REGRESSION_WARNING"
        else:
            overall_status = "PASS"

        report = RegressionReport(
            run_id=run_id,
            baseline_run_id=baseline.run_id,
            model_name=model_name,
            deltas=deltas,
            regressions=regressions,
            improvements=improvements,
            overall_status=overall_status,
        )

        reports = self._load_json(self.regressions_file)
        reports.append(report.model_dump())
        self._save_json(self.regressions_file, reports)

        print(
            f"Regression Report: {model_name} | baseline={baseline.run_id} | status={report.overall_status}"
        )
        for delta in deltas:
            print(
                f"  - {delta.metric}: baseline={delta.baseline_value:.4f}, "
                f"current={delta.current_value:.4f}, delta={delta.delta:.4f}, status={delta.status}"
            )

        return report
