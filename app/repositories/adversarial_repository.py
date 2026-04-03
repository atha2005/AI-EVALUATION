"""P3-058 repository methods for persisted adversarial artifacts."""

from __future__ import annotations

from sqlalchemy import or_, select

from app.models.db_models import (
    AdversarialCampaign,
    AdversarialCapabilityProfile,
    AdversarialFailureClassification,
    AdversarialImprovementReport,
    AdversarialSensitivityMap,
    EvalRun,
)
from app.repositories.base import BaseRepository


class AdversarialRepository(BaseRepository):
    """Access persisted adversarial artifacts with org-scoped filters."""

    def _run_clause(self, model, org_id: str, run_id: str):
        return or_(
            model.eval_run_id == run_id,
            model.eval_run_id.in_(
                select(EvalRun.id).where(
                    EvalRun.org_id == org_id,
                    EvalRun.run_id == run_id,
                )
            ),
        )

    async def get_capability_profile(self, *, org_id: str, record_id: str):
        result = await self.session.execute(
            select(AdversarialCapabilityProfile).where(
                AdversarialCapabilityProfile.id == record_id,
                AdversarialCapabilityProfile.org_id == org_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_capability_profiles(
        self,
        *,
        org_id: str,
        run_id: str | None = None,
        model_name: str | None = None,
    ):
        stmt = select(AdversarialCapabilityProfile).where(
            AdversarialCapabilityProfile.org_id == org_id
        )
        if run_id:
            stmt = stmt.where(self._run_clause(AdversarialCapabilityProfile, org_id, run_id))
        if model_name:
            stmt = stmt.where(AdversarialCapabilityProfile.model_name == model_name)
        result = await self.session.execute(stmt.order_by(AdversarialCapabilityProfile.created_at.desc()))
        return result.scalars().all()

    async def get_campaign(self, *, org_id: str, campaign_id: str):
        result = await self.session.execute(
            select(AdversarialCampaign).where(
                AdversarialCampaign.campaign_id == campaign_id,
                AdversarialCampaign.org_id == org_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_campaigns(
        self,
        *,
        org_id: str,
        run_id: str | None = None,
        model_name: str | None = None,
    ):
        stmt = select(AdversarialCampaign).where(AdversarialCampaign.org_id == org_id)
        if run_id:
            stmt = stmt.where(self._run_clause(AdversarialCampaign, org_id, run_id))
        if model_name:
            stmt = stmt.where(AdversarialCampaign.model_name == model_name)
        result = await self.session.execute(stmt.order_by(AdversarialCampaign.created_at.desc()))
        return result.scalars().all()

    async def list_failure_classifications(self, *, org_id: str, run_id: str):
        result = await self.session.execute(
            select(AdversarialFailureClassification)
            .where(
                AdversarialFailureClassification.org_id == org_id,
                self._run_clause(AdversarialFailureClassification, org_id, run_id),
            )
            .order_by(AdversarialFailureClassification.created_at.desc())
        )
        return result.scalars().all()

    async def get_improvement_report(
        self,
        *,
        org_id: str,
        run_id: str | None = None,
        model_name: str | None = None,
    ):
        stmt = select(AdversarialImprovementReport).where(
            AdversarialImprovementReport.org_id == org_id
        )
        if run_id:
            stmt = stmt.where(self._run_clause(AdversarialImprovementReport, org_id, run_id))
        if model_name:
            stmt = stmt.where(AdversarialImprovementReport.model_name == model_name)
        result = await self.session.execute(
            stmt.order_by(AdversarialImprovementReport.created_at.desc())
        )
        return result.scalars().first()

    async def get_sensitivity_map(
        self,
        *,
        org_id: str,
        run_id: str | None = None,
        model_name: str | None = None,
    ):
        stmt = select(AdversarialSensitivityMap).where(
            AdversarialSensitivityMap.org_id == org_id
        )
        if run_id:
            stmt = stmt.where(self._run_clause(AdversarialSensitivityMap, org_id, run_id))
        if model_name:
            stmt = stmt.where(AdversarialSensitivityMap.model_name == model_name)
        result = await self.session.execute(
            stmt.order_by(AdversarialSensitivityMap.created_at.desc())
        )
        return result.scalars().first()

    async def build_run_report(self, *, org_id: str, run_id: str) -> dict[str, object]:
        return {
            "run_id": run_id,
            "capability_profiles": await self.list_capability_profiles(org_id=org_id, run_id=run_id),
            "campaigns": await self.list_campaigns(org_id=org_id, run_id=run_id),
            "failure_classifications": await self.list_failure_classifications(org_id=org_id, run_id=run_id),
            "improvement_report": await self.get_improvement_report(org_id=org_id, run_id=run_id),
            "sensitivity_map": await self.get_sensitivity_map(org_id=org_id, run_id=run_id),
        }

    async def build_model_report(self, *, org_id: str, model_name: str) -> dict[str, object]:
        return {
            "model_name": model_name,
            "capability_profiles": await self.list_capability_profiles(org_id=org_id, model_name=model_name),
            "campaigns": await self.list_campaigns(org_id=org_id, model_name=model_name),
            "improvement_report": await self.get_improvement_report(org_id=org_id, model_name=model_name),
            "sensitivity_map": await self.get_sensitivity_map(org_id=org_id, model_name=model_name),
        }


__all__ = ["AdversarialRepository"]
