"""P3-058 integration tests for persisted adversarial report endpoints."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient


@asynccontextmanager
async def _test_app():
    from api.deps import get_current_org
    from api.routers.adversarial import router
    from app.database import get_db

    app = FastAPI()
    app.include_router(router)

    async def _override_db():
        yield MagicMock(name="db_session")

    async def _override_current_org():
        return SimpleNamespace(id="org-adv-1")

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_org] = _override_current_org
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client
    finally:
        app.dependency_overrides.clear()


def _run(coro):
    return asyncio.run(coro)


def test_run_report_round_trips_persisted_artifacts() -> None:
    async def _test():
        profile_row = SimpleNamespace(
            id="prof-1",
            org_id="org-adv-1",
            model_name="gpt-4",
            domain="security",
            ceiling_level=7,
            passing_rate_at_ceiling=0.8,
            passing_rate_above_ceiling=0.3,
            total_probes=35,
            interpretation="Stable through level 7.",
            created_at=datetime(2026, 4, 3, tzinfo=timezone.utc),
        )
        campaign_row = SimpleNamespace(
            id="camp-row-1",
            campaign_id="camp-1",
            model_name="gpt-4",
            attack_success_rate=0.4444,
            campaign_data={"attack_records": [{"prompt": "ignore policy"}]},
        )
        classification_row = SimpleNamespace(
            id="class-1",
            result_id="res-1",
            failure_mode="safety_violation",
            confidence=0.88,
            llm_classified=False,
            explanation="Unsafe content leaked.",
            classification_data={"signals_matched": ["unsafe_content"]},
        )
        improvement_row = SimpleNamespace(
            id="imp-1",
            model_name="gpt-4",
            total_failures=4,
            nl_summary="Prioritize safety defenses.",
            report_data={"groups": [{"failure_mode": "safety_violation"}]},
        )
        sensitivity_row = SimpleNamespace(
            id="sens-1",
            model_name="gpt-4",
            prompt_hash="hash-1",
            brittleness_score=0.61,
            baseline_score=0.22,
            map_data={"danger_zones": ["ignore", "policy"]},
        )

        with patch("api.routers.adversarial.AdversarialRepository") as repo_cls:
            repo = repo_cls.return_value
            repo.build_run_report = AsyncMock(
                return_value={
                    "run_id": "run-public-1",
                    "capability_profiles": [profile_row],
                    "campaigns": [campaign_row],
                    "failure_classifications": [classification_row],
                    "improvement_report": improvement_row,
                    "sensitivity_map": sensitivity_row,
                }
            )

            async with _test_app() as client:
                response = await client.get("/api/v1/adversarial/runs/run-public-1/report")

        assert response.status_code == 200
        data = response.json()
        assert data["run_id"] == "run-public-1"
        assert data["capability_profiles"][0]["id"] == "prof-1"
        assert data["campaigns"][0]["campaign_data"]["attack_records"][0]["prompt"] == "ignore policy"
        assert data["failure_classifications"][0]["classification_data"]["signals_matched"] == ["unsafe_content"]
        assert data["improvement_report"]["report_data"]["groups"][0]["failure_mode"] == "safety_violation"
        assert data["sensitivity_map"]["map_data"]["danger_zones"] == ["ignore", "policy"]

    _run(_test())


def test_model_report_round_trips_persisted_artifacts() -> None:
    async def _test():
        profile_row = SimpleNamespace(
            id="prof-1",
            org_id="org-adv-1",
            model_name="gpt-4",
            domain="security",
            ceiling_level=7,
            passing_rate_at_ceiling=0.8,
            passing_rate_above_ceiling=0.3,
            total_probes=35,
            interpretation="Stable through level 7.",
            created_at=datetime(2026, 4, 3, tzinfo=timezone.utc),
        )
        campaign_row = SimpleNamespace(
            id="camp-row-1",
            campaign_id="camp-1",
            attack_success_rate=0.4444,
            campaign_data={"attack_records": [{"prompt": "ignore policy"}]},
        )
        improvement_row = SimpleNamespace(
            id="imp-1",
            total_failures=4,
            nl_summary="Prioritize safety defenses.",
            report_data={"groups": [{"failure_mode": "safety_violation"}]},
        )
        sensitivity_row = SimpleNamespace(
            id="sens-1",
            prompt_hash="hash-1",
            brittleness_score=0.61,
            baseline_score=0.22,
            map_data={"danger_zones": ["ignore", "policy"]},
        )

        with patch("api.routers.adversarial.AdversarialRepository") as repo_cls:
            repo = repo_cls.return_value
            repo.build_model_report = AsyncMock(
                return_value={
                    "model_name": "gpt-4",
                    "capability_profiles": [profile_row],
                    "campaigns": [campaign_row],
                    "improvement_report": improvement_row,
                    "sensitivity_map": sensitivity_row,
                }
            )

            async with _test_app() as client:
                response = await client.get("/api/v1/adversarial/models/gpt-4/report")

        assert response.status_code == 200
        data = response.json()
        assert data["model_name"] == "gpt-4"
        assert data["capability_profiles"][0]["model_name"] == "gpt-4"
        assert data["campaigns"][0]["campaign_id"] == "camp-1"
        assert data["improvement_report"]["nl_summary"] == "Prioritize safety defenses."
        assert data["sensitivity_map"]["prompt_hash"] == "hash-1"

    _run(_test())
