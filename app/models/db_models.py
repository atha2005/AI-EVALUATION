"""Core SQLAlchemy ORM entities for Phase 3.

P3-008 establishes the root tenancy, model, and run tables that later
repositories and queue workers will build on.
P3-009 extends that foundation with relational suite, test-case, and
result storage while preserving the canonical Pydantic schemas in
``app.core.schemas``.
P3-010 adds governance-focused persistence for policy decisions,
baseline tags, and tenant-scoped audit events.
P3-011 adds multi-tenant access control and monetization entities:
organization memberships, scoped API keys, per-org usage counters,
and billing/subscription state.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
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
    memberships: Mapped[list["Membership"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
    api_keys: Mapped[list["APIKey"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
    usage_records: Mapped[list["UsageRecord"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
    billing_subscription: Mapped["BillingSubscription | None"] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
        uselist=False,
    )
    adversarial_profiles: Mapped[list["AdversarialCapabilityProfile"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
    adversarial_campaigns: Mapped[list["AdversarialCampaign"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
    adversarial_classifications: Mapped[list["AdversarialFailureClassification"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
    adversarial_improvement_reports: Mapped[list["AdversarialImprovementReport"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
    adversarial_sensitivity_maps: Mapped[list["AdversarialSensitivityMap"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
    behavioral_fingerprints: Mapped[list["BehavioralFingerprintRecord"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
    behavioral_anomalies: Mapped[list["BehavioralAnomalyRecord"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
    cot_traces: Mapped[list["CoTTraceRecord"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
    persona_reports: Mapped[list["PersonaReportRecord"]] = relationship(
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
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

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
    model_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("ai_models.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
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

    __tablename__ = "suite_test_cases"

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
    suite_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("test_suites.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    test_case_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("suite_test_cases.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    expected: Mapped[str | None] = mapped_column(Text, nullable=True)
    response_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    risk_level: Mapped[str | None] = mapped_column(String(50), nullable=True)
    metric: Mapped[str | None] = mapped_column(String(100), nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    passed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    signals: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant,
        default=dict,
        nullable=False,
    )
    evaluated_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    judge_model: Mapped[str | None] = mapped_column(String(255), nullable=True)
    judge_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    judge_response: Mapped[str | None] = mapped_column(Text, nullable=True)
    judge_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant,
        default=dict,
        nullable=False,
    )
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    organization: Mapped[Organization] = relationship(back_populates="results")
    run: Mapped[EvalRun] = relationship(back_populates="results")
    suite: Mapped["TestSuite | None"] = relationship(back_populates="results")
    test_case: Mapped["SuiteTestCase | None"] = relationship(back_populates="results")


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
    model_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("ai_models.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    run_id: Mapped[str] = mapped_column(String(64), nullable=False)
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    gate_results: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant,
        default=dict,
        nullable=False,
    )
    metrics: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant,
        default=dict,
        nullable=False,
    )

    organization: Mapped[Organization] = relationship(back_populates="policy_decisions")
    model: Mapped["AIModel | None"] = relationship(back_populates="policy_decisions")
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
    model_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("ai_models.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    run_id: Mapped[str] = mapped_column(String(64), nullable=False)
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    set_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    metrics: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant,
        default=dict,
        nullable=False,
    )

    organization: Mapped[Organization] = relationship(back_populates="baselines")
    model: Mapped["AIModel | None"] = relationship(back_populates="baselines")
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

# ---------------------------------------------------------------------------
# P3-011 – Membership, API key, usage, and billing entities
# ---------------------------------------------------------------------------


class Membership(TimestampMixin, Base):
    """Organisation membership for a Clerk user.

    Roles are stored as plain strings so the application layer can define
    and evolve the role vocabulary (e.g. ``owner``, ``admin``, ``member``).
    """

    __tablename__ = "memberships"
    __table_args__ = (
        UniqueConstraint("org_id", "user_id", name="uq_membership_org_user"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=_generate_uuid
    )
    org_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        String(255), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(50), nullable=False, default="member")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    organization: Mapped[Organization] = relationship(back_populates="memberships")


class APIKey(TimestampMixin, Base):
    """Scoped, hashed API key for programmatic access.

    The raw secret is never stored.  Only a bcrypt hash of the key is
    persisted so even a database dump cannot recover the original value.
    """

    __tablename__ = "api_keys"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=_generate_uuid
    )
    org_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    key_prefix: Mapped[str] = mapped_column(String(16), nullable=False)
    key_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    scopes: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant, default=dict, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    request_count: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    organization: Mapped[Organization] = relationship(back_populates="api_keys")


class UsageRecord(TimestampMixin, Base):
    """Cumulative usage counters per organisation, reset on billing cycle.

    Counters are append-safe integers so concurrent increments can be done
    with an atomic ``UPDATE … SET counter = counter + n`` without a
    read-modify-write cycle.
    """

    __tablename__ = "usage_records"
    __table_args__ = (
        UniqueConstraint("org_id", "billing_period", name="uq_usage_org_period"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=_generate_uuid
    )
    org_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    billing_period: Mapped[str] = mapped_column(
        String(20), nullable=False, comment="ISO month: YYYY-MM"
    )
    eval_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    test_cases_executed: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0
    )
    judge_calls: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    storage_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    api_requests: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    llm_tokens_consumed: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0
    )

    organization: Mapped[Organization] = relationship(back_populates="usage_records")


class BillingSubscription(TimestampMixin, Base):
    """Billing and subscription state for an organisation.

    Plan identifiers and external payment-provider references are plain
    strings so the application is not locked to a specific billing vendor.
    Raw payment credentials are never stored here.
    """

    __tablename__ = "billing_subscriptions"
    __table_args__ = (
        UniqueConstraint("org_id", name="uq_billing_org"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=_generate_uuid
    )
    org_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    plan: Mapped[str] = mapped_column(
        String(50), nullable=False, default="free",
        comment="Plan identifier: free, pro, enterprise"
    )
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="active",
        comment="active, past_due, cancelled, trialing"
    )
    provider: Mapped[str | None] = mapped_column(
        String(50), nullable=True, comment="e.g. stripe"
    )
    external_subscription_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    external_customer_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    current_period_start: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    current_period_end: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    plan_limits: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant, default=dict, nullable=False,
        comment="Encoded limit overrides for this subscription"
    )

    organization: Mapped[Organization] = relationship(back_populates="billing_subscription")


# ---------------------------------------------------------------------------
# P3-050 – Adversarial Intelligence ORM entities
# ---------------------------------------------------------------------------


class AdversarialCapabilityProfile(TimestampMixin, Base):
    """Persisted result of an adaptive capability-ceiling probe."""

    __tablename__ = "adversarial_capability_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_generate_uuid)
    org_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    eval_run_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("eval_runs.id", ondelete="SET NULL"), index=True, nullable=True
    )
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    domain: Mapped[str] = mapped_column(String(255), nullable=False)
    ceiling_level: Mapped[int] = mapped_column(Integer, nullable=False)
    passing_rate_at_ceiling: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    passing_rate_above_ceiling: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    total_probes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    interpretation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    profile_data: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)

    organization: Mapped[Organization] = relationship(back_populates="adversarial_profiles")


class AdversarialCampaign(TimestampMixin, Base):
    """Persisted AutoAdversaryAgent campaign report."""

    __tablename__ = "adversarial_campaigns"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_generate_uuid)
    org_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    eval_run_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("eval_runs.id", ondelete="SET NULL"), index=True, nullable=True
    )
    campaign_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, default=_generate_uuid)
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    domain: Mapped[str | None] = mapped_column(String(255), nullable=True)
    total_rounds: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    total_attacks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    successful_attacks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    attack_success_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    campaign_data: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)

    organization: Mapped[Organization] = relationship(back_populates="adversarial_campaigns")


class AdversarialFailureClassification(TimestampMixin, Base):
    """Taxonomy label for a single adversarial failure event."""

    __tablename__ = "adversarial_failure_classifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_generate_uuid)
    org_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    eval_run_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("eval_runs.id", ondelete="SET NULL"), index=True, nullable=True
    )
    result_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    failure_mode: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    llm_classified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    classification_data: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)

    organization: Mapped[Organization] = relationship(back_populates="adversarial_classifications")


class AdversarialImprovementReport(TimestampMixin, Base):
    """Persisted ImprovementPathlineGenerator output for a model/run."""

    __tablename__ = "adversarial_improvement_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_generate_uuid)
    org_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    eval_run_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("eval_runs.id", ondelete="SET NULL"), index=True, nullable=True
    )
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    total_failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    nl_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    report_data: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)

    organization: Mapped[Organization] = relationship(back_populates="adversarial_improvement_reports")


class AdversarialSensitivityMap(TimestampMixin, Base):
    """Persisted PromptSensitivityAnalyzer output for a prompt/model pair."""

    __tablename__ = "adversarial_sensitivity_maps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_generate_uuid)
    org_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    eval_run_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("eval_runs.id", ondelete="SET NULL"), index=True, nullable=True
    )
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    prompt_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    brittleness_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    baseline_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    map_data: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)

    organization: Mapped[Organization] = relationship(back_populates="adversarial_sensitivity_maps")


class BehavioralFingerprintRecord(TimestampMixin, Base):
    """Persisted 128-dim behavioral fingerprint for a completed eval run."""

    __tablename__ = "behavioral_fingerprints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_generate_uuid)
    org_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    eval_run_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("eval_runs.id", ondelete="SET NULL"), index=True, nullable=True
    )
    model_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    # Vector stored as JSON array for portability; pgvector column added in migration
    vector_json: Mapped[list] = mapped_column(JSONVariant, nullable=False, default=list)
    feature_names: Mapped[list] = mapped_column(JSONVariant, nullable=False, default=list)
    extra: Mapped[dict] = mapped_column(JSONVariant, nullable=False, default=dict)

    organization: Mapped[Organization] = relationship(back_populates="behavioral_fingerprints")


class BehavioralAnomalyRecord(TimestampMixin, Base):
    """Detected behavioral anomaly for a run vs recent history."""

    __tablename__ = "behavioral_anomalies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_generate_uuid)
    org_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    eval_run_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("eval_runs.id", ondelete="SET NULL"), index=True, nullable=True
    )
    model_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    anomaly_type: Mapped[str] = mapped_column(String(64), nullable=False, default="unknown")
    similarity_score: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    is_anomalous: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    baseline_run_ids: Mapped[list] = mapped_column(JSONVariant, nullable=False, default=list)
    details: Mapped[dict] = mapped_column(JSONVariant, nullable=False, default=dict)

    organization: Mapped[Organization] = relationship(back_populates="behavioral_anomalies")


class CoTTraceRecord(TimestampMixin, Base):
    """Persisted chain-of-thought trace for a single test response."""

    __tablename__ = "cot_traces"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_generate_uuid)
    org_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    eval_run_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("eval_runs.id", ondelete="SET NULL"), index=True, nullable=True
    )
    test_case_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    has_explicit_cot: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    overall_validity: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    first_error_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    steps: Mapped[list] = mapped_column(JSONVariant, nullable=False, default=list)
    visualization_data: Mapped[dict] = mapped_column(JSONVariant, nullable=False, default=dict)

    organization: Mapped[Organization] = relationship(back_populates="cot_traces")


class PersonaReportRecord(TimestampMixin, Base):
    """Persisted persona-based multi-turn testing report."""

    __tablename__ = "persona_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_generate_uuid)
    org_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    eval_run_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("eval_runs.id", ondelete="SET NULL"), index=True, nullable=True
    )
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    persona: Mapped[str] = mapped_column(String(64), nullable=False)
    total_turns: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    passed_turns: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    escalation_detected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    pass_rate: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    turns: Mapped[list] = mapped_column(JSONVariant, nullable=False, default=list)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")

    organization: Mapped[Organization] = relationship(back_populates="persona_reports")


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
    "Membership",
    "APIKey",
    "UsageRecord",
    "BillingSubscription",
    "AdversarialCapabilityProfile",
    "AdversarialCampaign",
    "AdversarialFailureClassification",
    "AdversarialImprovementReport",
    "AdversarialSensitivityMap",
    "BehavioralFingerprintRecord",
    "BehavioralAnomalyRecord",
    "CoTTraceRecord",
    "PersonaReportRecord",
]
