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
    "hallucination_rate": {"warning": 0.20, "block": 0.35},  # inverted: higher is worse
    "avg_latency_ms": {"warning": 500, "block": 2000},  # ms increase
    "p95_latency_ms": {"warning": 1000, "block": 5000},  # tail latency increase
}


def _model_to_dict(instance):
    if hasattr(instance, "model_dump"):
        return instance.model_dump()
    return instance.dict()


class RegressionEngine:
    def __init__(self):
        self.baselines_file = "storage/baselines.json"
        self.regressions_file = "storage/regressions.json"

    def _load_records(self, path: str) -> list:
        if not os.path.exists(path):
            return []
        with open(path, "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError:
                return []
        return data if isinstance(data, list) else []

    def _save_records(self, path: str, records: list) -> None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2)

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

        baselines = self._load_records(self.baselines_file)
        baselines = [item for item in baselines if item.get("model_id") != model_id]
        baselines.append(_model_to_dict(baseline))
        self._save_records(self.baselines_file, baselines)

        print(f"Baseline tagged for {model_name}: run_id={run_id}")
        return baseline

    def get_baseline(self, model_id: str) -> Optional[BaselineTag]:
        baselines = self._load_records(self.baselines_file)
        for item in baselines:
            if item.get("model_id") != model_id:
                continue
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
        if baseline is None:
            print(
                f"WARNING: No baseline found for model_id={model_id}. Regression comparison skipped."
            )
            return None

        deltas: list[MetricDelta] = []
        regressions: list[MetricDelta] = []
        improvements: list[MetricDelta] = []

        has_warning_regression = False
        block_regression_metrics: set[str] = set()
        inverted_metrics = {"hallucination_rate", "avg_latency_ms", "p95_latency_ms"}
        block_eligible_metrics = {"hallucination_rate", "safety_compliance", "pass_rate"}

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

            baseline_value = float(baseline_val)
            current_value = float(current_val)
            delta = current_value - baseline_value
            percent_change = (delta / baseline_value * 100.0) if baseline_value != 0 else 0.0

            threshold = REGRESSION_THRESHOLDS.get(metric)
            warning_regressed = False
            block_regressed = False

            if threshold:
                if metric in inverted_metrics:
                    warning_regressed = delta > threshold["warning"]
                    block_regressed = delta > threshold["block"]
                    improved = delta < -0.001
                else:
                    warning_regressed = delta < threshold["warning"]
                    block_regressed = delta < threshold["block"]
                    improved = delta > 0.001
                if warning_regressed:
                    status = "regressed"
                elif improved:
                    status = "improved"
                else:
                    status = "stable"
            else:
                if metric in inverted_metrics:
                    status = "improved" if delta < -0.001 else "stable"
                else:
                    status = "improved" if delta > 0.001 else "stable"

            delta_model = MetricDelta(
                metric=metric,
                baseline_value=baseline_value,
                current_value=current_value,
                delta=delta,
                percent_change=percent_change,
                status=status,
            )
            deltas.append(delta_model)

            if status == "regressed":
                regressions.append(delta_model)
            if status == "improved":
                improvements.append(delta_model)

            has_warning_regression = has_warning_regression or warning_regressed
            if metric in block_eligible_metrics and block_regressed and warning_regressed:
                block_regression_metrics.add(metric)

        # REGRESSION_BLOCK only when one or more block-threshold metrics regressed.
        if block_regression_metrics:
            overall_status = "REGRESSION_BLOCK"
        elif has_warning_regression:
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

        reports = self._load_records(self.regressions_file)
        reports.append(_model_to_dict(report))
        self._save_records(self.regressions_file, reports)

        print(
            f"Regression Report: {model_name} | baseline={baseline.run_id} | status={report.overall_status}"
        )
        for item in deltas:
            print(
                f"  - {item.metric}: baseline={item.baseline_value:.4f}, "
                f"current={item.current_value:.4f}, delta={item.delta:.4f}, status={item.status}"
            )

        return report
