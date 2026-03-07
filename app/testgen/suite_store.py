import json
import os

from app.core.schemas import TestSuite


class SuiteStore:
    def __init__(self, storage_path: str = "storage/suites.json"):
        self.storage_path = storage_path
        storage_dir = os.path.dirname(self.storage_path)
        if storage_dir:
            os.makedirs(storage_dir, exist_ok=True)
        if not os.path.exists(self.storage_path):
            with open(self.storage_path, "w") as f:
                json.dump([], f, indent=2)

    def _load_all(self) -> list[dict]:
        with open(self.storage_path, "r") as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError:
                return []
        return data if isinstance(data, list) else []

    def _save_all(self, suites: list[dict]) -> None:
        with open(self.storage_path, "w") as f:
            json.dump(suites, f, indent=2)

    def save_suite(self, suite: TestSuite) -> None:
        suites = self._load_all()
        suite_data = suite.dict()

        for idx, existing in enumerate(suites):
            if existing.get("id") == suite.id:
                suites[idx] = suite_data
                self._save_all(suites)
                return

        suites.append(suite_data)
        self._save_all(suites)

    def load_suite(self, suite_id: str) -> TestSuite | None:
        suites = self._load_all()
        for suite in suites:
            if suite.get("id") == suite_id:
                return TestSuite(**suite)
        return None

    def lock_suite(self, suite_id: str) -> None:
        suites = self._load_all()
        for idx, suite in enumerate(suites):
            if suite.get("id") != suite_id:
                continue

            if suite.get("is_locked"):
                print(f"WARNING: Suite {suite_id} is already locked.")
                return

            suite["is_locked"] = True
            suites[idx] = suite
            self._save_all(suites)
            return

    def list_suites(self) -> list[dict]:
        suites = self._load_all()
        result = []
        for suite in suites:
            test_cases = suite.get("test_cases", [])
            test_count = len(test_cases) if isinstance(test_cases, list) else 0
            result.append(
                {
                    "id": suite.get("id"),
                    "name": suite.get("name"),
                    "domain": suite.get("domain"),
                    "test_count": test_count,
                    "is_locked": bool(suite.get("is_locked", False)),
                    "created_at": suite.get("created_at"),
                }
            )
        return result
