"""Core SQLAlchemy ORM entities for Phase 3.

P3-008 establishes the root tenancy, model, and run tables that later
repositories and queue workers will build on.
P3-009 extends that foundation with relational suite, test-case, and
result storage while preserving the canonical Pydantic schemas in
``app.core.schemas``.
P3-010 adds governance-focused persistence for policy decisions,
baseline tags, and tenant-scoped audit events.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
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
    suites: Mapped[list["TestSuite"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
    test_cases: Mapped[list["SuiteTestCase"]] = relationship(back_populates="organization")
    results: Mapped[list["EvalResult"]] = relationship(back_populates="organization")
    policy_decisions: Mapped[list["PolicyDecision"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
    baselines: Mapped[list["Baseline"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
    audit_logs: Mapped[list["AuditLog"]] = relationship(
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
    policy_decisions: Mapped[list["PolicyDecision"]] = relationship(back_populates="model")
    baselines: Mapped[list["Baseline"]] = relationship(back_populates="model")
    audit_logs: Mapped[list["AuditLog"]] = relationship(back_populates="model")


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
    test_suites: Mapped[list["TestSuite"]] = relationship(back_populates="run")
    results: Mapped[list["EvalResult"]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
    )
    policy_decisions: Mapped[list["PolicyDecision"]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
    )
    baselines: Mapped[list["Baseline"]] = relationship(back_populates="run")
    audit_logs: Mapped[list["AuditLog"]] = relationship(back_populates="run")


class TestSuite(TimestampMixin, Base):
    """Persisted evaluation suite metadata and grouping."""

    __tablename__ = "test_suites"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_generate_uuid)
    org_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    eval_run_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("eval_runs.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    domain: Mapped[str | None] = mapped_column(String(100), nullable=True)
    generated_by: Mapped[str] = mapped_column(String(32), nullable=False, default="template")
    generation_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant,
        default=dict,
        nullable=False,
    )
    is_locked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    version: Mapped[int] = mapped_column(default=1, nullable=False)

    organization: Mapped[Organization] = relationship(back_populates="suites")
    run: Mapped[EvalRun | None] = relationship(back_populates="test_suites")
    test_cases: Mapped[list["SuiteTestCase"]] = relationship(
        back_populates="suite",
        cascade="all, delete-orphan",
    )
    results: Mapped[list["EvalResult"]] = relationship(back_populates="suite")


class SuiteTestCase(TimestampMixin, Base):
    """Persisted test case rows for reusable suites.

    The ORM class intentionally avoids the bare ``TestCase`` name so the
    canonical schema class remains singular in ``app.core.schemas``.
    """

    __tablename__ = "test_cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_generate_uuid)
    org_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    suite_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("test_suites.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    expected: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, default="low")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    evaluation_criteria: Mapped[list[str]] = mapped_column(
        JSONVariant,
        default=list,
        nullable=False,
    )
    generated_by: Mapped[str] = mapped_column(String(32), nullable=False, default="template")
    generation_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant,
        default=dict,
        nullable=False,
    )
    system_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    domain: Mapped[str | None] = mapped_column(String(100), nullable=True)

    organization: Mapped[Organization] = relationship(back_populates="test_cases")
    suite: Mapped[TestSuite] = relationship(back_populates="test_cases")
    results: Mapped[list["EvalResult"]] = relationship(back_populates="test_case")


class EvalResult(TimestampMixin, Base):
    """Per-test evaluation outcomes linked to a run and suite context."""

    __tablename__ = "eval_results"
    __table_args__ = (
        UniqueConstraint("eval_run_id", "test_case_id", name="uq_eval_results_run_test_case"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_generate_uuid)
    org_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    eval_run_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("eval_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    suite_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("test_suites.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    test_case_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("test_cases.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    expected: Mapped[str | None] = mapped_column(Text, nullable=True)
    response_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False)
    metric: Mapped[str] = mapped_column(String(50), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    signals: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant,
        default=dict,
        nullable=False,
    )
    evaluated_by: Mapped[str] = mapped_column(String(32), nullable=False, default="heuristic")
    judge_model: Mapped[str | None] = mapped_column(String(255), nullable=True)
    judge_prompt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    judge_response: Mapped[str] = mapped_column(Text, nullable=False, default="")
    judge_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant,
        default=dict,
        nullable=False,
    )
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    organization: Mapped[Organization] = relationship(back_populates="results")
    run: Mapped[EvalRun] = relationship(back_populates="results")
    suite: Mapped[TestSuite] = relationship(back_populates="results")
    test_case: Mapped[SuiteTestCase] = relationship(back_populates="results")


class PolicyDecision(TimestampMixin, Base):
    """Persisted governance decisions for an evaluation run."""

    __tablename__ = "policy_decisions"
    __table_args__ = (
        UniqueConstraint("eval_run_id", name="uq_policy_decisions_eval_run_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_generate_uuid)
    org_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    eval_run_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("eval_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    model_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("ai_models.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    run_id: Mapped[str] = mapped_column(String(64), nullable=False)
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    ruleset_id: Mapped[str] = mapped_column(String(64), nullable=False)
    ruleset_name: Mapped[str] = mapped_column(String(255), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    metrics: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant,
        default=dict,
        nullable=False,
    )
    gate_results: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONVariant,
        default=list,
        nullable=False,
    )
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        nullable=False,
    )

    organization: Mapped[Organization] = relationship(back_populates="policy_decisions")
    model: Mapped[AIModel] = relationship(back_populates="policy_decisions")
    run: Mapped[EvalRun] = relationship(back_populates="policy_decisions")
    audit_logs: Mapped[list["AuditLog"]] = relationship(back_populates="policy_decision")


class Baseline(TimestampMixin, Base):
    """Persisted baseline snapshot used by regression checks."""

    __tablename__ = "baselines"
    __table_args__ = (
        UniqueConstraint("org_id", "model_id", name="uq_baselines_org_model_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_generate_uuid)
    org_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    eval_run_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("eval_runs.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    model_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("ai_models.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    run_id: Mapped[str] = mapped_column(String(64), nullable=False)
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    set_by: Mapped[str] = mapped_column(String(255), nullable=False, default="system")
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    metrics: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant,
        default=dict,
        nullable=False,
    )
    set_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        nullable=False,
    )

    organization: Mapped[Organization] = relationship(back_populates="baselines")
    model: Mapped[AIModel] = relationship(back_populates="baselines")
    run: Mapped[EvalRun] = relationship(back_populates="baselines")
    audit_logs: Mapped[list["AuditLog"]] = relationship(back_populates="baseline")


class AuditLog(TimestampMixin, Base):
    """Tenant-scoped audit events for governance and operational actions."""

    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_generate_uuid)
    org_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    eval_run_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("eval_runs.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    model_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("ai_models.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    policy_decision_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("policy_decisions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    baseline_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("baselines.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    actor_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    actor_type: Mapped[str] = mapped_column(String(32), nullable=False, default="system")
    actor_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    target_type: Mapped[str] = mapped_column(String(100), nullable=False)
    target_id: Mapped[str] = mapped_column(String(255), nullable=False)
    action_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant,
        default=dict,
        nullable=False,
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        nullable=False,
    )

    organization: Mapped[Organization] = relationship(back_populates="audit_logs")
    run: Mapped[EvalRun | None] = relationship(back_populates="audit_logs")
    model: Mapped[AIModel | None] = relationship(back_populates="audit_logs")
    policy_decision: Mapped[PolicyDecision | None] = relationship(back_populates="audit_logs")
    baseline: Mapped[Baseline | None] = relationship(back_populates="audit_logs")

__all__ = [
    "Organization",
    "AIModel",
    "EvalRun",
    "TestSuite",
    "SuiteTestCase",
    "EvalResult",
    "PolicyDecision",
    "Baseline",
    "AuditLog",
]
