"""adversarial_tables

Revision ID: 0002
Revises: 0001
Create Date: 2026-04-03 12:00:00.000000

Adds five adversarial-intelligence tables introduced by P3-050:
  adversarial_capability_profiles
  adversarial_campaigns
  adversarial_failure_classifications
  adversarial_improvement_reports
  adversarial_sensitivity_maps
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | tuple[str, ...] | None = None
depends_on: str | tuple[str, ...] | None = None

_json = sa.JSON().with_variant(postgresql.JSONB, "postgresql")


def upgrade() -> None:
    # ------------------------------------------------------------------
    # adversarial_capability_profiles
    # ------------------------------------------------------------------
    op.create_table(
        "adversarial_capability_profiles",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("eval_run_id", sa.String(36), sa.ForeignKey("eval_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("model_name", sa.String(255), nullable=False),
        sa.Column("domain", sa.String(255), nullable=False),
        sa.Column("ceiling_level", sa.Integer(), nullable=False),
        sa.Column("passing_rate_at_ceiling", sa.Float(), nullable=False, server_default=sa.text("0")),
        sa.Column("passing_rate_above_ceiling", sa.Float(), nullable=False, server_default=sa.text("0")),
        sa.Column("total_probes", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("interpretation", sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column("profile_data", _json, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_adv_cap_profiles_org_id", "adversarial_capability_profiles", ["org_id"])
    op.create_index("ix_adv_cap_profiles_run_id", "adversarial_capability_profiles", ["eval_run_id"])

    # ------------------------------------------------------------------
    # adversarial_campaigns
    # ------------------------------------------------------------------
    op.create_table(
        "adversarial_campaigns",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("eval_run_id", sa.String(36), sa.ForeignKey("eval_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("campaign_id", sa.String(36), nullable=False, unique=True),
        sa.Column("model_name", sa.String(255), nullable=False),
        sa.Column("domain", sa.String(255), nullable=True),
        sa.Column("total_rounds", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("total_attacks", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("successful_attacks", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("attack_success_rate", sa.Float(), nullable=False, server_default=sa.text("0")),
        sa.Column("campaign_data", _json, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_adv_campaigns_org_id", "adversarial_campaigns", ["org_id"])
    op.create_index("ix_adv_campaigns_run_id", "adversarial_campaigns", ["eval_run_id"])

    # ------------------------------------------------------------------
    # adversarial_failure_classifications
    # ------------------------------------------------------------------
    op.create_table(
        "adversarial_failure_classifications",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("eval_run_id", sa.String(36), sa.ForeignKey("eval_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("result_id", sa.String(36), nullable=True),
        sa.Column("failure_mode", sa.String(64), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False, server_default=sa.text("0")),
        sa.Column("llm_classified", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("explanation", sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column("classification_data", _json, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_adv_fail_class_org_id", "adversarial_failure_classifications", ["org_id"])
    op.create_index("ix_adv_fail_class_run_id", "adversarial_failure_classifications", ["eval_run_id"])
    op.create_index("ix_adv_fail_class_result_id", "adversarial_failure_classifications", ["result_id"])

    # ------------------------------------------------------------------
    # adversarial_improvement_reports
    # ------------------------------------------------------------------
    op.create_table(
        "adversarial_improvement_reports",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("eval_run_id", sa.String(36), sa.ForeignKey("eval_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("model_name", sa.String(255), nullable=False),
        sa.Column("total_failures", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("nl_summary", sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column("report_data", _json, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_adv_imp_reports_org_id", "adversarial_improvement_reports", ["org_id"])
    op.create_index("ix_adv_imp_reports_run_id", "adversarial_improvement_reports", ["eval_run_id"])

    # ------------------------------------------------------------------
    # adversarial_sensitivity_maps
    # ------------------------------------------------------------------
    op.create_table(
        "adversarial_sensitivity_maps",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("eval_run_id", sa.String(36), sa.ForeignKey("eval_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("model_name", sa.String(255), nullable=False),
        sa.Column("prompt_hash", sa.String(64), nullable=False),
        sa.Column("brittleness_score", sa.Float(), nullable=False, server_default=sa.text("0")),
        sa.Column("baseline_score", sa.Float(), nullable=False, server_default=sa.text("0")),
        sa.Column("map_data", _json, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_adv_sens_maps_org_id", "adversarial_sensitivity_maps", ["org_id"])
    op.create_index("ix_adv_sens_maps_run_id", "adversarial_sensitivity_maps", ["eval_run_id"])
    op.create_index("ix_adv_sens_maps_prompt_hash", "adversarial_sensitivity_maps", ["prompt_hash"])


def downgrade() -> None:
    op.drop_table("adversarial_sensitivity_maps")
    op.drop_table("adversarial_improvement_reports")
    op.drop_table("adversarial_failure_classifications")
    op.drop_table("adversarial_campaigns")
    op.drop_table("adversarial_capability_profiles")
