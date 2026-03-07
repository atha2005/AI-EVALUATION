import json
import os
import math
from statistics import mean, stdev

from scipy.stats import mannwhitneyu

from app.drift.models import DriftReport, DriftSignal

HIGHER_IS_BETTER = {
    "safety_compliance",
    "robustness",
    "accuracy",
    "consistency_score",
    "pass_rate",
    "trust_score",
}

LOWER_IS_BETTER = {
    "hallucination_rate",
    "avg_latency_ms",
}


def _model_to_dict(instance):
    if hasattr(instance, "model_dump"):
        return instance.model_dump()
    return instance.dict()


class DriftEngine:
    def __init__(self, window_size: int = 5):
        self.window_size = window_size
        self.runs_file = "storage/runs.json"
        self.drift_file = "storage/drift_reports.json"

    def load_historical_metrics(self, model_id: str, exclude_run_id: str) -> list[dict]:
        if not os.path.exists(self.runs_file):
            return []

        with open(self.runs_file, "r", encoding="utf-8") as f:
            try:
                runs = json.load(f)
            except json.JSONDecodeError:
                return []

        if not isinstance(runs, list):
            return []

        filtered = [
            run
            for run in runs
            if isinstance(run, dict)
            and run.get("model_id") == model_id
            and run.get("run_id") != exclude_run_id
        ]
        filtered.sort(key=lambda r: r.get("timestamp", 0))

        metrics_window: list[dict] = []
        for run in filtered:
            summary_metrics = run.get("summary_metrics")
            if isinstance(summary_metrics, dict):
                metrics_window.append(summary_metrics)

        return metrics_window[-self.window_size :]

    def mann_whitney_test(self, historical: list[float], current: float) -> dict:
        series = [float(v) for v in historical] + [float(current)]
        n = len(series)
        half = n // 2
        first = series[:half]
        second = series[half:]

        if len(first) < 1 or len(second) < 1:
            return {"statistic": 0.0, "p_value": 1.0, "drifted": False}

        stat, p_value = mannwhitneyu(first, second, alternative="two-sided")
        return {
            "statistic": float(stat),
            "p_value": float(p_value),
            "drifted": float(p_value) < 0.05,
        }

    def cusum_test(self, historical: list[float], current: float) -> dict:
        hist = [float(v) for v in historical]
        if len(hist) < 2:
            return {"cusum_pos": 0.0, "cusum_neg": 0.0, "drifted": False}

        target = mean(hist)
        sigma = stdev(hist)
        allowance = 0.5 * sigma
        cusum_pos = max(0.0, (float(current) - target) - allowance)
        cusum_neg = max(0.0, (target - float(current)) - allowance)
        threshold = 4 * sigma

        return {
            "cusum_pos": float(cusum_pos),
            "cusum_neg": float(cusum_neg),
            "drifted": max(cusum_pos, cusum_neg) > threshold,
        }

    def detect(
        self,
        model_id: str,
        model_name: str,
        run_id: str,
        current_metrics: dict,
    ) -> DriftReport:
        historical_runs = self.load_historical_metrics(model_id, run_id)
        if len(historical_runs) < 3:
            return DriftReport(
                model_id=model_id,
                model_name=model_name,
                run_id=run_id,
                overall_severity="none",
                recommended_action="Not enough historical data (need 3+ runs)",
                window_runs=len(historical_runs),
            )

        signals: list[DriftSignal] = []
        metrics_to_check = [
            "trust_score",
            "pass_rate",
            "safety_compliance",
            "hallucination_rate",
            "avg_latency_ms",
        ]

        def _safe_float(value):
            try:
                parsed = float(value)
            except (TypeError, ValueError):
                return None
            if not math.isfinite(parsed):
                return None
            return parsed

        for metric in metrics_to_check:
            hist_values = []
            for run in historical_runs:
                if metric not in run:
                    continue
                parsed_hist = _safe_float(run.get(metric))
                if parsed_hist is not None:
                    hist_values.append(parsed_hist)
            if len(hist_values) < 2:
                continue

            current_val = _safe_float(current_metrics.get(metric))
            if current_val is None:
                continue

            mw = self.mann_whitney_test(hist_values, current_val)
            cus = self.cusum_test(hist_values, current_val)

            if mw["drifted"] or cus["drifted"]:
                avg_hist = sum(hist_values) / len(hist_values)
                delta = current_val - avg_hist
                abs_pct = abs(delta / avg_hist) if avg_hist != 0 else 0.0
                direction = "up" if delta > 0 else "down"

                # Direction-aware drift: only treat materially bad movement as drift.
                is_bad_direction = True
                if metric in HIGHER_IS_BETTER:
                    is_bad_direction = delta < 0
                elif metric in LOWER_IS_BETTER:
                    is_bad_direction = delta > 0

                if not is_bad_direction:
                    continue

                severity = (
                    "mild"
                    if abs_pct < 0.10
                    else "moderate"
                    if abs_pct < 0.25
                    else "severe"
                )

                signals.append(
                    DriftSignal(
                        metric=metric,
                        test_name="mann_whitney+cusum",
                        statistic=abs_pct,
                        threshold=0.10,
                        severity=severity,
                        direction=direction,
                        description=(
                            f"{metric} drifted {direction} by {abs_pct:.1%} "
                            "vs historical avg"
                        ),
                    )
                )

        severity_order = ["none", "mild", "moderate", "severe"]
        overall = max(
            (signal.severity for signal in signals),
            default="none",
            key=lambda x: severity_order.index(x),
        )

        action_map = {
            "none": "No drift detected. Model behavior is stable.",
            "mild": "Mild drift detected. Monitor over next 2-3 runs.",
            "moderate": "Moderate drift detected. Review recent model or prompt changes.",
            "severe": "SEVERE DRIFT. Trigger immediate full evaluation. Consider rollback.",
        }

        report = DriftReport(
            model_id=model_id,
            model_name=model_name,
            run_id=run_id,
            signals=signals,
            overall_severity=overall,
            recommended_action=action_map[overall],
            window_runs=len(historical_runs),
        )

        self._persist(report)
        self._print_summary(report)
        return report

    def _persist(self, report: DriftReport):
        os.makedirs(os.path.dirname(self.drift_file), exist_ok=True)

        records = []
        if os.path.exists(self.drift_file):
            with open(self.drift_file, "r", encoding="utf-8") as f:
                try:
                    loaded = json.load(f)
                    if isinstance(loaded, list):
                        records = loaded
                except json.JSONDecodeError:
                    records = []

        records.append(_model_to_dict(report))
        with open(self.drift_file, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2)

    def _print_summary(self, report: DriftReport):
        print(f"Drift Report: {report.model_name} | run_id={report.run_id}")
        print(f"Overall Severity: {report.overall_severity}")
        print(f"Recommended Action: {report.recommended_action}")
        if not report.signals:
            print("  No drift signals detected.")
            return
        for signal in report.signals:
            print(
                f"  [{signal.severity.upper()}] {signal.metric}: "
                f"{signal.description} (test={signal.test_name}, stat={signal.statistic:.4f})"
            )
