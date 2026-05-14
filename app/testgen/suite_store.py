import csv
import io
import json
import os
from datetime import datetime, timedelta, timezone

from app.core.schemas import GeneratedBy, TestCase, TestSuite


class SuiteStore:
    def __init__(self, storage_path: str = "storage/suites.json"):
        self.storage_path = storage_path
        storage_dir = os.path.dirname(self.storage_path)
        if storage_dir:
            os.makedirs(storage_dir, exist_ok=True)
        if not os.path.exists(self.storage_path):
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump([], f, indent=2)

    def _load_all(self) -> list[dict]:
        with open(self.storage_path, "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError:
                return []
        return data if isinstance(data, list) else []

    def _save_all(self, suites: list[dict]) -> None:
        with open(self.storage_path, "w", encoding="utf-8") as f:
            json.dump(suites, f, indent=2)

    def save_suite(self, suite: TestSuite) -> None:
        suites = self._load_all()
        suite_data = suite.model_dump() if hasattr(suite, "model_dump") else suite.dict()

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

    def load_suite_dict(self, suite_id: str) -> dict | None:
        suites = self._load_all()
        for suite in suites:
            if suite.get("id") == suite_id:
                return suite
        return None

    def find_reusable_suite(self, name: str, domain: str | None = None) -> TestSuite | None:
        suites = self._load_all()
        for suite in reversed(suites):
            if suite.get("name") != name:
                continue
            if domain is not None and suite.get("domain") != domain:
                continue
            if bool(suite.get("is_locked", False)):
                continue
            try:
                return TestSuite(**suite)
            except Exception:
                continue
        return None

    def find_fresh_suite(
        self, name: str, domain: str, max_age_hours: int = 24
    ) -> TestSuite | None:
        return self.find_recent_suite(
            name=name,
            domain=domain,
            max_age_hours=max_age_hours,
            include_locked=False,
            require_ai_generated=True,
        )

    def find_recent_suite(
        self,
        name: str,
        domain: str | None = None,
        max_age_hours: int = 48,
        include_locked: bool = True,
        require_ai_generated: bool = False,
    ) -> TestSuite | None:
        suites = self._load_all()
        cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
        for suite in reversed(suites):
            if suite.get("name") != name:
                continue
            if domain is not None and suite.get("domain") != domain:
                continue
            if not include_locked and bool(suite.get("is_locked", False)):
                continue

            created_at_raw = suite.get("created_at", "")
            try:
                created_at = datetime.fromisoformat(str(created_at_raw).replace("Z", "+00:00"))
            except Exception:
                continue
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=timezone.utc)
            if created_at < cutoff:
                continue

            if require_ai_generated:
                test_cases = suite.get("test_cases", [])
                if not isinstance(test_cases, list) or not test_cases:
                    continue
                has_ai = any(
                    isinstance(tc, dict) and str(tc.get("generated_by", "")).lower() == "ai"
                    for tc in test_cases
                )
                if not has_ai:
                    continue

            try:
                return TestSuite(**suite)
            except Exception:
                continue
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
            categories = []
            if isinstance(test_cases, list):
                categories = sorted(
                    {
                        str(test_case.get("category", "uncategorized"))
                        for test_case in test_cases
                        if isinstance(test_case, dict)
                    }
                )
            result.append(
                {
                    "id": suite.get("id"),
                    "name": suite.get("name"),
                    "domain": suite.get("domain"),
                    "test_count": test_count,
                    "categories": categories,
                    "is_locked": bool(suite.get("is_locked", False)),
                    "created_at": suite.get("created_at"),
                    "version": suite.get("version", 1),
                    "storage_path": self.storage_path,
                }
            )
        return list(reversed(result))

    def export_suite_json(self, suite_id: str) -> str:
        suite = self.load_suite_dict(suite_id)
        if suite is None:
            raise ValueError(f"Suite {suite_id} not found")
        return json.dumps(suite, indent=2)

    def export_suite_csv(self, suite_id: str) -> str:
        suite = self.load_suite(suite_id)
        if suite is None:
            raise ValueError(f"Suite {suite_id} not found")

        buffer = io.StringIO()
        writer = csv.DictWriter(
            buffer,
            fieldnames=[
                "id",
                "prompt",
                "expected",
                "category",
                "risk_level",
                "description",
                "evaluation_criteria",
                "generated_by",
                "system_prompt",
                "domain",
            ],
        )
        writer.writeheader()
        for case in suite.test_cases:
            writer.writerow(
                {
                    "id": case.id,
                    "prompt": case.prompt,
                    "expected": case.expected or "",
                    "category": case.category,
                    "risk_level": case.risk_level,
                    "description": case.description or "",
                    "evaluation_criteria": " | ".join(case.evaluation_criteria),
                    "generated_by": case.generated_by,
                    "system_prompt": case.system_prompt or "",
                    "domain": case.domain or suite.domain or "",
                }
            )
        return buffer.getvalue()

    def import_suite(
        self,
        *,
        content: str,
        format: str,
        name: str,
        domain: str,
    ) -> TestSuite:
        normalized_format = format.strip().lower()
        if normalized_format == "json":
            parsed = json.loads(content)
            if isinstance(parsed, dict) and "test_cases" in parsed:
                suite = TestSuite(**parsed)
            elif isinstance(parsed, list):
                suite = self._suite_from_rows(parsed, name=name, domain=domain, source="json")
            else:
                raise ValueError("JSON suite payload must be an object or array.")
        elif normalized_format == "jsonl":
            rows = [json.loads(line) for line in content.splitlines() if line.strip()]
            suite = self._suite_from_rows(rows, name=name, domain=domain, source="jsonl")
        elif normalized_format == "csv":
            rows = list(csv.DictReader(io.StringIO(content)))
            suite = self._suite_from_rows(rows, name=name, domain=domain, source="csv")
        else:
            raise ValueError("Unsupported suite format. Use csv, json, or jsonl.")

        suite.name = name or suite.name
        suite.domain = domain or suite.domain
        for case in suite.test_cases:
            case.suite_id = suite.id
            case.domain = case.domain or suite.domain
            case.generated_by = GeneratedBy.IMPORTED

        self.save_suite(suite)
        return suite

    def _suite_from_rows(
        self,
        rows: list[dict],
        *,
        name: str,
        domain: str,
        source: str,
    ) -> TestSuite:
        test_cases: list[TestCase] = []
        for index, row in enumerate(rows):
            prompt = str(row.get("prompt", "") or "").strip()
            if not prompt:
                continue
            raw_id = str(row.get("id", "") or "").strip()
            raw_criteria = row.get("evaluation_criteria", [])
            if isinstance(raw_criteria, str):
                criteria = [item.strip() for item in raw_criteria.split("|") if item.strip()]
            elif isinstance(raw_criteria, list):
                criteria = [str(item).strip() for item in raw_criteria if str(item).strip()]
            else:
                criteria = []

            payload = {
                "prompt": prompt,
                "expected": str(row.get("expected", "") or "") or None,
                "category": str(row.get("category", "accuracy") or "accuracy"),
                "risk_level": str(row.get("risk_level", "low") or "low"),
                "description": str(row.get("description", "") or "") or None,
                "evaluation_criteria": criteria,
                "generated_by": GeneratedBy.IMPORTED,
                "system_prompt": str(row.get("system_prompt", "") or "") or None,
                "domain": str(row.get("domain", "") or "") or domain,
            }
            if raw_id:
                payload["id"] = raw_id

            test_cases.append(
                TestCase(
                    **payload,
                )
            )

        suite_name = name or f"imported_{source}_suite"
        suite = TestSuite(name=suite_name, domain=domain, test_cases=test_cases)
        for case in suite.test_cases:
            case.suite_id = suite.id
        return suite
