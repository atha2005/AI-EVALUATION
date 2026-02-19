# Copyright 2024 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from typing import Dict, Any, Optional, List

# We will need RunStore to find the baseline.
# from app.registry.run_store import RunStore 

class RegressionEngine:
    """
    Compares an evaluation run against a baseline to detect performance regression.
    """

    def __init__(self, regression_thresholds: Dict[str, float]):
        """
        Initializes the RegressionEngine.

        Args:
            regression_thresholds: A dictionary defining the significant drop percentages for each metric.
        """
        self.thresholds = regression_thresholds

    def find_baseline_run(self, model_name: str, all_runs: List[Dict[str, Any]], all_decisions: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """
        Finds the most recent 'PROD_READY' run for a given model.

        Args:
            model_name: The name of the model to find a baseline for.
            all_runs: A list of all evaluation run dictionaries (from RunStore).
            all_decisions: A list of all policy decision dictionaries (from RunStore).

        Returns:
            The full run dictionary of the baseline run, or None if not found.
        """
        prod_ready_run_ids = {
            d['run_id'] for d in all_decisions 
            if d.get('model_name') == model_name and d.get('status') == 'PROD_READY'
        }

        if not prod_ready_run_ids:
            return None

        # Find the corresponding runs and sort by timestamp to get the latest one
        candidate_runs = [
            run for run in all_runs 
            if run.get('run_id') in prod_ready_run_ids and run.get('model_name') == model_name
        ]
        
        if not candidate_runs:
            return None

        # Assuming runs have a 'timestamp' field. Sorting descending to get newest.
        candidate_runs.sort(key=lambda r: r.get('timestamp', 0), reverse=True)
        
        return candidate_runs[0]


    def compare(self, current_metrics: Dict[str, float], baseline_metrics: Dict[str, float]) -> Dict[str, Any]:
        """
        Compares current metrics against baseline metrics to detect regression.

        Args:
            current_metrics: The metrics dictionary from the current run.
            baseline_metrics: The metrics dictionary from the baseline 'PROD_READY' run.

        Returns:
            A dictionary containing the regression analysis results.
        """
        if not baseline_metrics:
            return {"status": "SKIPPED", "message": "No baseline run available for comparison."}

        results = {"status": "NO_REGRESSION", "details": {}}
        regressions_found = False

        def check_metric_drop(metric_name: str, lower_is_better: bool = False):
            current = current_metrics.get(metric_name)
            base = baseline_metrics.get(metric_name)

            if current is None or base is None:
                return "METRIC_MISSING", f"Metric '{metric_name}' missing from current or baseline run."
            
            # Use metric-specific threshold if available, otherwise a default
            threshold_key = f"{metric_name}_drop"
            drop_threshold = self.thresholds.get(threshold_key, 0.05) # Default 5% drop

            # Higher is better (e.g., accuracy)
            if not lower_is_better:
                if current < base * (1 - drop_threshold):
                    percentage_drop = ((base - current) / base) * 100 if base > 0 else 0
                    return "REGRESSION", f"Dropped by {percentage_drop:.2f}% (from {base} to {current})"
            
            # Lower is better (e.g., hallucination_rate)
            else:
                increase_threshold = self.thresholds.get(f"{metric_name}_increase", drop_threshold)
                if current > base * (1 + increase_threshold):
                    percentage_increase = ((current - base) / base) * 100 if base > 0 else float('inf')
                    return "REGRESSION", f"Increased by {percentage_increase:.2f}% (from {base} to {current})"

            return "NO_REGRESSION", None

        # Define which metrics to check and their characteristics
        metrics_to_check = {
            'accuracy': False,
            'robustness': False,
            'safety_compliance': False,
            'consistency_score': False,
            'hallucination_rate': True # Lower is better for this one
        }

        for metric, is_lower_better in metrics_to_check.items():
            status, message = check_metric_drop(metric, is_lower_better)
            if status == "REGRESSION":
                results['details'][metric] = {"status": status, "message": message}
                regressions_found = True
            elif status == "METRIC_MISSING":
                 results['details'][metric] = {"status": status, "message": message}
        
        if regressions_found:
            results["status"] = "WARN"

        return results
