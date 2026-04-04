"""behavioral_tables

Revision ID: 0003
Revises: 0002
Create Date: 2026-04-04 00:00:00.000000

Adds four behavioral-intelligence tables introduced by P3-059:
  behavioral_fingerprints
  behavioral_anomalies
  cot_traces
  persona_reports

Also enables the pgvector extension (no-op on SQLite / non-pg engines).
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | tuple[str, ...] | None = None
depends_on: str | tuple[str, ...] | None = None

_json = sa.JSON().with_variant(postgresql.JSONB, "postgresql")


def _enable_pgvector() -> None:
    """Enable the pgvector extension on PostgreSQL; silently skip on other DBs."""
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        bind.execute(sa.text("CREATE EXTENSION IF NOT EXISTS vector"))


def upgrade() -> None:
    _enable_pgvector()

    op.create_table(
        "behavioral_fingerprints",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "org_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "eval_run_id",
            sa.String(36),
            sa.ForeignKey("eval_runs.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column("model_name", sa.String(255), nullable=False, index=True),
        sa.Column("vector_json", _json, nullable=False, server_default="[]"),
        sa.Column("feature_names", _json, nullable=False, server_default="[]"),
        sa.Column("extra", _json, nullable=False, server_default="{}"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    op.create_table(
        "behavioral_anomalies",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "org_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "eval_run_id",
            sa.String(36),
            sa.ForeignKey("eval_runs.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column("model_name", sa.String(255), nullable=False, index=True),
        sa.Column("anomaly_type", sa.String(64), nullable=False, server_default="unknown"),
        sa.Column("similarity_score", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("is_anomalous", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("baseline_run_ids", _json, nullable=False, server_default="[]"),
        sa.Column("details", _json, nullable=False, server_default="{}"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    op.create_table(
        "cot_traces",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "org_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "eval_run_id",
            sa.String(36),
            sa.ForeignKey("eval_runs.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column("test_case_id", sa.String(36), nullable=True, index=True),
        sa.Column("model_name", sa.String(255), nullable=False),
        sa.Column("has_explicit_cot", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("overall_validity", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("first_error_index", sa.Integer, nullable=True),
        sa.Column("steps", _json, nullable=False, server_default="[]"),
        sa.Column("visualization_data", _json, nullable=False, server_default="{}"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    op.create_table(
        "persona_reports",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "org_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "eval_run_id",
            sa.String(36),
            sa.ForeignKey("eval_runs.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column("model_name", sa.String(255), nullable=False),
        sa.Column("persona", sa.String(64), nullable=False),
        sa.Column("total_turns", sa.Integer, nullable=False, server_default="0"),
        sa.Column("passed_turns", sa.Integer, nullable=False, server_default="0"),
        sa.Column("escalation_detected", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("pass_rate", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("turns", _json, nullable=False, server_default="[]"),
        sa.Column("summary", sa.Text, nullable=False, server_default=""),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )


def downgrade() -> None:
    op.drop_table("persona_reports")
    op.drop_table("cot_traces")
    op.drop_table("behavioral_anomalies")
    op.drop_table("behavioral_fingerprints")
