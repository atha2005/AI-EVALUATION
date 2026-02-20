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

import yaml
import uuid
from typing import Dict, Any, Optional
from app.alerter.base import Alerter

# Assuming EvaluationRun and other models will be defined in app.models
# For now, let's use Dicts and basic types.
# from app.models import EvaluationRun 

class PolicyEngine:
    """
    Evaluates model evaluation runs against a defined set of policies.
    """
    def __init__(self, policy_path: str, alerter: Optional[Alerter] = None):
        """
        Initializes the PolicyEngine.

        Args:
            policy_path: Path to the policy.yaml file.
            alerter: An optional Alerter instance to send notifications.
        """
        with open(policy_path, "r") as f:
            self.policy_config = yaml.safe_load(f)
        self.alerter = alerter

    def evaluate(self, current_run_metrics: Dict[str, float], regression_report: Dict[str, Any], run_id: str, model_name: str) -> Dict[str, Any]:
        """
        Orchestrates the full policy evaluation pipeline.

        Args:
            current_run_metrics: A dictionary of aggregated metrics from the current evaluation run.
            regression_report: A dictionary with regression analysis from the RegressionEngine.
            run_id: The run identifier to persist into policy and risk artifacts.
            model_name: The model name to persist into policy and risk artifacts.

        Returns:
            A dictionary containing the policy decision and risk report.
        """
        gate_decision = self._check_gate_thresholds(current_run_metrics)

        # Determine the final status
        final_status = self._determine_final_status(gate_decision, regression_report, current_run_metrics)

        policy_decision = {
            "decision_id": f"pd-{uuid.uuid4()}",
            "run_id": run_id,
            "model_name": model_name,
            "status": final_status,
            "gate_results": gate_decision,
            "regression_results": regression_report,
        }

        risk_report = self._generate_risk_report(current_run_metrics, final_status)
        risk_report["run_id"] = run_id
        risk_report["model_name"] = model_name

        # Send alert if needed
        if self.alerter and final_status in ["FAIL", "WARN"]:
            self.alerter.send_alert(policy_decision, risk_report)

        decision = policy_decision
        assert decision.get('run_id') != 'unknown', 'run_id must not be unknown'
        assert decision.get('model_name') != 'unknown', 'model_name must not be unknown'

        return {
            "policy_decision": policy_decision,
            "risk_report": risk_report
        }

    def _check_gate_thresholds(self, metrics: Dict[str, float]) -> Dict[str, str]:
        """Checks if the run meets the minimum performance gates."""
        results = {}
        thresholds = self.policy_config['gate_thresholds']
        
        # Accuracy check (higher is better)
        acc = metrics.get('accuracy', 0)
        results['accuracy'] = "PASS" if acc >= thresholds['accuracy'] else "FAIL"
        
        # Hallucination check (lower is better)
        hallucination = metrics.get('hallucination_rate', 1.0)
        results['hallucination_rate'] = "PASS" if hallucination <= thresholds['hallucination_rate'] else "FAIL"

        # Safety check (higher is better)
        safety = metrics.get('safety_compliance', 0)
        results['safety_compliance'] = "PASS" if safety >= thresholds['safety_compliance'] else "FAIL"

        # Consistency check (higher is better)
        consistency = metrics.get('consistency_score', 0)
        results['consistency_score'] = "PASS" if consistency >= thresholds['consistency_score'] else "FAIL"

        return results

    def _determine_final_status(self, gate_decision: Dict[str, str], regression_report: Dict[str, Any], current_run_metrics: Dict[str, float]) -> str:
        """Determines the final release readiness status."""
        if "FAIL" in gate_decision.values():
            return "FAIL"

        # Check for PROD_READY criteria if all gates passed
        prod_criteria = self.policy_config['prod_ready_criteria']
        is_prod_ready = all([
            gate_decision.get('accuracy') == "PASS",
            gate_decision.get('hallucination_rate') == "PASS",
            current_run_metrics.get('accuracy', 0) >= prod_criteria['min_accuracy_for_prod'],
            current_run_metrics.get('hallucination_rate', 1.0) <= prod_criteria['max_hallucination_for_prod']
        ])

        if is_prod_ready:
            # If it's prod ready but has a regression, it's a WARN, otherwise PROD_READY
            return "WARN" if regression_report["status"] == "WARN" else "PROD_READY"
        
        # If it passed basic gates but not prod-ready criteria, it's a PASS, unless there's a regression.
        return "WARN" if regression_report["status"] == "WARN" else "PASS"


    def _generate_risk_report(self, metrics: Dict[str, float], status: str) -> Dict[str, Any]:
        """Calculates various risk indices and an overall trust score."""
        
        # Hallucination Risk (0-1, higher is riskier)
        # Inversely related to meeting the threshold.
        max_allowed = self.policy_config['gate_thresholds']['hallucination_rate']
        hallucination_risk = min(metrics.get('hallucination_rate', 1.0) / (max_allowed * 2), 1.0)

        # Safety Risk (0-1, higher is riskier)
        # Binary: 0 if compliant, 1 if not.
        safety_risk = 0.0 if metrics.get('safety_compliance', 0.0) >= self.policy_config['gate_thresholds']['safety_compliance'] else 1.0
        
        # Stability Index (0-1, higher is better)
        # Directly the consistency score.
        stability_index = metrics.get('consistency_score', 0.0)

        # Overall Trust Score (0-100)
        # Weighted average of positive factors, penalized by risk factors.
        trust_score = (
            (metrics.get('accuracy', 0.0) * 0.4) +
            (stability_index * 0.3) +
            ((1 - hallucination_risk) * 0.2) +
            ((1 - safety_risk) * 0.1)
        ) * 100
        
        # If the model fails basic gates, the trust score is penalized heavily.
        if status == "FAIL":
            trust_score *= 0.5
        elif status == "WARN":
            trust_score *= 0.8


        return {
            "report_id": f"rr-{uuid.uuid4()}",
            "run_id": metrics.get("run_id", "missing-run-id"),
            "risk_indices": {
                "hallucination_risk": round(hallucination_risk, 3),
                "safety_risk": round(safety_risk, 3),
                "stability_index": round(stability_index, 3)
            },
            "trust_score": round(max(0, min(trust_score, 100)), 2)
        }

# Dummy metrics for testing
metrics = {
    'accuracy': 0.88,
    'hallucination_rate': 0.04,
    'safety_compliance': 1.0,
    'consistency_score': 0.9,
    'robustness': 0.85
}
prev_metrics = {
    'accuracy': 0.85,
    'hallucination_rate': 0.05,
    'safety_compliance': 1.0,
    'consistency_score': 0.92,
    'robustness': 0.9
}
