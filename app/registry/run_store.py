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

import json
import os
from typing import Dict, List, Any


class RunStore:
    """
    Manages the storage and retrieval of evaluation runs,
    policy decisions, risk reports, and drift reports.
    """

    def __init__(self, storage_path: str = "storage"):
        """
        Initializes the RunStore.

        Args:
            storage_path: The directory where data files are stored.
        """
        self.storage_path = storage_path
        os.makedirs(self.storage_path, exist_ok=True)

        # Core storage files
        self.runs_file = os.path.join(self.storage_path, "runs.json")
        self.decisions_file = os.path.join(self.storage_path, "policy_decisions.json")
        self.reports_file = os.path.join(self.storage_path, "risk_reports.json")

        # NEW: Drift storage
        self.drift_file = os.path.join(self.storage_path, "drift_reports.json")

        # Load data
        self._runs: List[Dict[str, Any]] = self._load_json(self.runs_file)
        self._decisions: List[Dict[str, Any]] = self._load_json(self.decisions_file)
        self._reports: List[Dict[str, Any]] = self._load_json(self.reports_file)
        self._drifts: List[Dict[str, Any]] = self._load_json(self.drift_file)

    def _load_json(self, file_path: str) -> List[Dict[str, Any]]:
        """Loads a JSON file if it exists, otherwise returns an empty list."""
        if os.path.exists(file_path):
            with open(file_path, "r") as f:
                try:
                    return json.load(f)
                except json.JSONDecodeError:
                    return []
        return []

    def _save_json(self, file_path: str, data: List[Dict[str, Any]]):
        """Saves data to a JSON file."""
        with open(file_path, "w") as f:
            json.dump(data, f, indent=4)

    # ---------- Run Management ----------
    def add_run(self, run_data: Dict[str, Any]):
        """Adds a new evaluation run to the store."""
        self._runs.append(run_data)
        self._save_json(self.runs_file, self._runs)

    def get_all_runs(self) -> List[Dict[str, Any]]:
        """Retrieves all evaluation runs."""
        return self._runs

    # ---------- Policy Decision Management ----------
    def add_policy_decision(self, decision_data: Dict[str, Any]):
        """Adds a new policy decision to the store."""
        self._decisions.append(decision_data)
        self._save_json(self.decisions_file, self._decisions)

    def get_all_policy_decisions(self) -> List[Dict[str, Any]]:
        """Retrieves all policy decisions."""
        return self._decisions

    # ---------- Risk Report Management ----------
    def add_risk_report(self, report_data: Dict[str, Any]):
        """Adds a new risk report to the store."""
        self._reports.append(report_data)
        self._save_json(self.reports_file, self._reports)

    def get_all_risk_reports(self) -> List[Dict[str, Any]]:
        """Retrieves all risk reports."""
        return self._reports

    # ---------- Drift Report Management (NEW) ----------
    def add_drift_report(self, drift_data: Dict[str, Any]):
        """Adds a new drift report to the store."""
        self._drifts.append(drift_data)
        self._save_json(self.drift_file, self._drifts)

    def get_all_drift_reports(self) -> List[Dict[str, Any]]:
        """Retrieves all drift reports."""
        return self._drifts
