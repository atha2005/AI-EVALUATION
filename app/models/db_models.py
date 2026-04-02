"""Core SQLAlchemy ORM entities for Phase 3.

P3-008 establishes the root tenancy, model, and run tables that later
repositories and queue workers will build on.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, JSON, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _generate_uuid() -> str:
    return str(uuid4())


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


JSONVariant = JSON().with_variant(JSONB, "postgresql")


class TimestampMixin:
    """Shared audit timestamps for mutable ORM records."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        onupdate=_utc_now,
        nullable=False,
    )


class Organization(TimestampMixin, Base):
    """Tenant root record for all Phase 3 persisted data."""

    __tablename__ = "organizations"
    __table_args__ = (
        UniqueConstraint("external_org_id", name="uq_organizations_external_org_id"),
        UniqueConstraint("slug", name="uq_organizations_slug"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_generate_uuid)
    external_org_id: Mapped[str | None] = mapped_column(
        String(255),
        index=True,
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str | None] = mapped_column(
        String(255),
        index=True,
        nullable=True,
    )

    models: Mapped[list["AIModel"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
    runs: Mapped[list["EvalRun"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
class AIModel(TimestampMixin, Base):
    """Registered model metadata scoped to an organization."""

    __tablename__ = "ai_models"
    __table_args__ = (
        UniqueConstraint("model_id", name="uq_ai_models_model_id"),
        UniqueConstraint("org_id", "model_name", name="uq_ai_models_org_model_name"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_generate_uuid)
    org_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    model_id: Mapped[str] = mapped_column(
        String(36),
        index=True,
        nullable=False,
        default=_generate_uuid,
    )
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    provider: Mapped[str] = mapped_column(String(100), nullable=False)
    provider_model_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    parameters: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant,
        default=dict,
        nullable=False,
    )
    provider_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant,
        default=dict,
        nullable=False,
    )

    organization: Mapped[Organization] = relationship(back_populates="models")
    runs: Mapped[list["EvalRun"]] = relationship(back_populates="model")


class EvalRun(TimestampMixin, Base):
    """Persisted evaluation run state and summary metrics."""

    __tablename__ = "eval_runs"
    __table_args__ = (
        UniqueConstraint("run_id", name="uq_eval_runs_run_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_generate_uuid)
    org_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    model_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("ai_models.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    run_id: Mapped[str] = mapped_column(
        String(64),
        index=True,
        nullable=False,
    )
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    domain: Mapped[str | None] = mapped_column(String(100), nullable=True)
    eval_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="balanced")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    metrics: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant,
        default=dict,
        nullable=False,
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    organization: Mapped[Organization] = relationship(back_populates="runs")
    model: Mapped[AIModel] = relationship(back_populates="runs")
__all__ = [
    "Organization",
    "AIModel",
    "EvalRun",
]
