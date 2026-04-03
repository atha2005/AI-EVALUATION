"""initial_schema

Revision ID: 0001
Revises:
Create Date: 2026-04-03 00:00:00.000000

Creates all Phase 3 ORM tables: organizations, ai_models, eval_runs,
test_suites, suite_test_cases, eval_results, policy_decisions, baselines,
audit_logs, memberships, api_keys, usage_records, billing_subscriptions.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: str | None = None
branch_labels: str | tuple[str, ...] | None = None
depends_on: str | tuple[str, ...] | None = None

# ---------------------------------------------------------------------------
# JSON column – use JSONB on PostgreSQL, JSON elsewhere
# ---------------------------------------------------------------------------

_json = sa.JSON().with_variant(postgresql.JSONB, "postgresql")


def upgrade() -> None:
    # ------------------------------------------------------------------
    # organizations
    # ------------------------------------------------------------------
    op.create_table(
        "organizations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("external_org_id", sa.String(255), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("external_org_id", name="uq_organizations_external_org_id"),
        sa.UniqueConstraint("slug", name="uq_organizations_slug"),
    )
    op.create_index("ix_organizations_external_org_id", "organizations", ["external_org_id"])
    op.create_index("ix_organizations_slug", "organizations", ["slug"])

    # ------------------------------------------------------------------
    # ai_models
    # ------------------------------------------------------------------
    op.create_table(
        "ai_models",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model_id", sa.String(255), nullable=False),
        sa.Column("model_name", sa.String(255), nullable=False),
        sa.Column("provider", sa.String(100), nullable=False),
        sa.Column("provider_model_id", sa.String(255), nullable=True),
        sa.Column("version", sa.String(100), nullable=True),
        sa.Column("parameters", _json, nullable=False),
        sa.Column("provider_metadata", _json, nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("model_id", name="uq_ai_models_model_id"),
        sa.UniqueConstraint("org_id", "model_name", name="uq_ai_models_org_model_name"),
    )
    op.create_index("ix_ai_models_org_id", "ai_models", ["org_id"])

    # ------------------------------------------------------------------
    # eval_runs
    # ------------------------------------------------------------------
    op.create_table(
        "eval_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model_id", sa.String(36), sa.ForeignKey("ai_models.id", ondelete="SET NULL"), nullable=True),
        sa.Column("run_id", sa.String(36), nullable=False),
        sa.Column("model_name", sa.String(255), nullable=False),
        sa.Column("domain", sa.String(100), nullable=True),
        sa.Column("eval_mode", sa.String(50), nullable=False, server_default=sa.text("'balanced'")),
        sa.Column("status", sa.String(50), nullable=False, server_default=sa.text("'PENDING'")),
        sa.Column("metrics", _json, nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("run_id", name="uq_eval_runs_run_id"),
    )
    op.create_index("ix_eval_runs_org_id", "eval_runs", ["org_id"])
    op.create_index("ix_eval_runs_run_id", "eval_runs", ["run_id"])

    # ------------------------------------------------------------------
    # test_suites
    # ------------------------------------------------------------------
    op.create_table(
        "test_suites",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("eval_run_id", sa.String(36), sa.ForeignKey("eval_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("domain", sa.String(100), nullable=True),
        sa.Column("generated_by", sa.String(100), nullable=True),
        sa.Column("generation_metadata", _json, nullable=False),
        sa.Column("is_locked", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_test_suites_org_id", "test_suites", ["org_id"])

    # ------------------------------------------------------------------
    # suite_test_cases
    # ------------------------------------------------------------------
    op.create_table(
        "suite_test_cases",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("suite_id", sa.String(36), sa.ForeignKey("test_suites.id", ondelete="CASCADE"), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("expected", sa.Text(), nullable=True),
        sa.Column("category", sa.String(100), nullable=True),
        sa.Column("risk_level", sa.String(50), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("evaluation_criteria", sa.Text(), nullable=True),
        sa.Column("generated_by", sa.String(100), nullable=True),
        sa.Column("generation_metadata", _json, nullable=False),
        sa.Column("system_prompt", sa.Text(), nullable=True),
        sa.Column("domain", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_suite_test_cases_org_id", "suite_test_cases", ["org_id"])
    op.create_index("ix_suite_test_cases_suite_id", "suite_test_cases", ["suite_id"])

    # ------------------------------------------------------------------
    # eval_results
    # ------------------------------------------------------------------
    op.create_table(
        "eval_results",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("eval_run_id", sa.String(36), sa.ForeignKey("eval_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("test_case_id", sa.String(36), sa.ForeignKey("suite_test_cases.id", ondelete="SET NULL"), nullable=True),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("expected", sa.Text(), nullable=True),
        sa.Column("response_text", sa.Text(), nullable=True),
        sa.Column("category", sa.String(100), nullable=True),
        sa.Column("risk_level", sa.String(50), nullable=True),
        sa.Column("metric", sa.String(100), nullable=True),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("passed", sa.Boolean(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("signals", _json, nullable=False),
        sa.Column("evaluated_by", sa.String(100), nullable=True),
        sa.Column("judge_model", sa.String(255), nullable=True),
        sa.Column("judge_prompt", sa.Text(), nullable=True),
        sa.Column("judge_response", sa.Text(), nullable=True),
        sa.Column("judge_metadata", _json, nullable=False),
        sa.Column("latency_ms", sa.Float(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("eval_run_id", "test_case_id", name="uq_eval_result_run_test"),
    )
    op.create_index("ix_eval_results_org_id", "eval_results", ["org_id"])
    op.create_index("ix_eval_results_eval_run_id", "eval_results", ["eval_run_id"])

    # ------------------------------------------------------------------
    # policy_decisions
    # ------------------------------------------------------------------
    op.create_table(
        "policy_decisions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("eval_run_id", sa.String(36), sa.ForeignKey("eval_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model_id", sa.String(36), sa.ForeignKey("ai_models.id", ondelete="SET NULL"), nullable=True),
        sa.Column("run_id", sa.String(36), nullable=False),
        sa.Column("model_name", sa.String(255), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("gate_results", _json, nullable=False),
        sa.Column("metrics", _json, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("eval_run_id", name="uq_policy_decision_run"),
    )
    op.create_index("ix_policy_decisions_org_id", "policy_decisions", ["org_id"])

    # ------------------------------------------------------------------
    # baselines
    # ------------------------------------------------------------------
    op.create_table(
        "baselines",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model_id", sa.String(36), sa.ForeignKey("ai_models.id", ondelete="SET NULL"), nullable=True),
        sa.Column("run_id", sa.String(36), nullable=False),
        sa.Column("model_name", sa.String(255), nullable=False),
        sa.Column("metrics", _json, nullable=False),
        sa.Column("set_by", sa.String(255), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("org_id", "model_id", name="uq_baseline_org_model"),
    )
    op.create_index("ix_baselines_org_id", "baselines", ["org_id"])

    # ------------------------------------------------------------------
    # audit_logs
    # ------------------------------------------------------------------
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("eval_run_id", sa.String(36), sa.ForeignKey("eval_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("model_id", sa.String(36), sa.ForeignKey("ai_models.id", ondelete="SET NULL"), nullable=True),
        sa.Column("policy_decision_id", sa.String(36), sa.ForeignKey("policy_decisions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("baseline_id", sa.String(36), sa.ForeignKey("baselines.id", ondelete="SET NULL"), nullable=True),
        sa.Column("actor_id", sa.String(255), nullable=False),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("target_type", sa.String(100), nullable=False),
        sa.Column("target_id", sa.String(255), nullable=False),
        sa.Column("action_metadata", _json, nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_logs_org_id", "audit_logs", ["org_id"])

    # ------------------------------------------------------------------
    # memberships
    # ------------------------------------------------------------------
    op.create_table(
        "memberships",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(255), nullable=False),
        sa.Column("role", sa.String(50), nullable=False, server_default=sa.text("'member'")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("org_id", "user_id", name="uq_membership_org_user"),
    )
    op.create_index("ix_memberships_user_id", "memberships", ["user_id"])

    # ------------------------------------------------------------------
    # api_keys
    # ------------------------------------------------------------------
    op.create_table(
        "api_keys",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("key_prefix", sa.String(16), nullable=False),
        sa.Column("key_hash", sa.String(255), nullable=False),
        sa.Column("scopes", _json, nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("request_count", sa.BigInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_api_keys_org_id", "api_keys", ["org_id"])

    # ------------------------------------------------------------------
    # usage_records
    # ------------------------------------------------------------------
    op.create_table(
        "usage_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("billing_period", sa.String(20), nullable=False),
        sa.Column("eval_runs", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("test_cases_executed", sa.BigInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column("judge_calls", sa.BigInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column("storage_bytes", sa.BigInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column("api_requests", sa.BigInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column("llm_tokens_consumed", sa.BigInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("org_id", "billing_period", name="uq_usage_org_period"),
    )
    op.create_index("ix_usage_records_org_id", "usage_records", ["org_id"])

    # ------------------------------------------------------------------
    # billing_subscriptions
    # ------------------------------------------------------------------
    op.create_table(
        "billing_subscriptions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan", sa.String(50), nullable=False, server_default=sa.text("'free'")),
        sa.Column("status", sa.String(50), nullable=False, server_default=sa.text("'active'")),
        sa.Column("provider", sa.String(50), nullable=True),
        sa.Column("external_subscription_id", sa.String(255), nullable=True),
        sa.Column("external_customer_id", sa.String(255), nullable=True),
        sa.Column("current_period_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("current_period_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("plan_limits", _json, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("org_id", name="uq_billing_org"),
    )
    op.create_index("ix_billing_subscriptions_org_id", "billing_subscriptions", ["org_id"])


def downgrade() -> None:
    op.drop_table("billing_subscriptions")
    op.drop_table("usage_records")
    op.drop_table("api_keys")
    op.drop_table("memberships")
    op.drop_table("audit_logs")
    op.drop_table("baselines")
    op.drop_table("policy_decisions")
    op.drop_table("eval_results")
    op.drop_table("suite_test_cases")
    op.drop_table("test_suites")
    op.drop_table("eval_runs")
    op.drop_table("ai_models")
    op.drop_table("organizations")
