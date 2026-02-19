from typing import Dict, List, Any
from statistics import mean
import uuid
import time


class DriftEngine:
    """
    Detects temporal performance drift across multiple runs of the same model.
    """

    def __init__(self, window_size: int = 5, drift_thresholds: Dict[str, float] | None = None):
        self.window_size = window_size
        self.thresholds = drift_thresholds or {
            "accuracy": 0.07,
            "robustness": 0.10,
            "consistency_score": 0.08,
            "hallucination_rate": 0.05
        }

    def detect(
        self,
        model_name: str,
        all_runs: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Detect drift using rolling baseline comparison.
        """

        model_runs = [
            r for r in all_runs if r.get("model_name") == model_name
        ]

        if len(model_runs) < self.window_size:
            return {
                "status": "INSUFFICIENT_DATA",
                "message": "Not enough runs for drift detection"
            }

        # Sort by time
        model_runs.sort(key=lambda r: r.get("timestamp", 0))

        recent_runs = model_runs[-self.window_size:]
        baseline_runs = recent_runs[:-1]
        current_run = recent_runs[-1]

        baseline_metrics = self._compute_baseline(baseline_runs)
        drift_results = {}

        drift_detected = False

        for metric, threshold in self.thresholds.items():
            current_value = current_run["summary_metrics"].get(metric)
            baseline_value = baseline_metrics.get(metric)

            if current_value is None or baseline_value is None:
                continue

            delta = current_value - baseline_value

            # hallucination_rate → lower is better
            if metric == "hallucination_rate":
                if delta > threshold:
                    drift_detected = True
                    drift_results[metric] = {
                        "baseline": baseline_value,
                        "current": current_value,
                        "delta": round(delta, 4)
                    }
            else:
                if delta < -threshold:
                    drift_detected = True
                    drift_results[metric] = {
                        "baseline": baseline_value,
                        "current": current_value,
                        "delta": round(delta, 4)
                    }

        return {
            "drift_id": f"drift-{uuid.uuid4()}",
            "model_name": model_name,
            "run_id": current_run["run_id"],
            "status": "DRIFT_DETECTED" if drift_detected else "NO_DRIFT",
            "baseline_metrics": baseline_metrics,
            "drift_metrics": drift_results,
            "timestamp": time.time()
        }

    def _compute_baseline(self, runs: List[Dict[str, Any]]) -> Dict[str, float]:
        baseline = {}
        for metric in runs[0]["summary_metrics"].keys():
            values = [
                r["summary_metrics"].get(metric)
                for r in runs
                if isinstance(r["summary_metrics"].get(metric), (int, float))
            ]
            if values:
                baseline[metric] = round(mean(values), 4)
        return baseline
