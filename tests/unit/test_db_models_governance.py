"""P3-010: unit coverage for governance ORM entities."""

from __future__ import annotations

from sqlalchemy import UniqueConstraint

from app.models.db_models import (
    AIModel,
    AuditLog,
    Baseline,
    EvalRun,
    Organization,
    PolicyDecision,
)


def _unique_constraint_columns(table) -> set[frozenset[str]]:
    return {
        frozenset(constraint.columns.keys())
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint)
    }


def test_policy_decision_columns_defaults_constraints_and_relationships():
    table = PolicyDecision.__table__
    columns = set(table.columns.keys())

    assert table.name == "policy_decisions"
    assert {
        "id",
        "org_id",
        "eval_run_id",
        "model_id",
        "run_id",
        "model_name",
        "ruleset_id",
        "ruleset_name",
        "decision",
        "metrics",
        "gate_results",
        "notes",
        "decided_at",
        "created_at",
        "updated_at",
    } <= columns
    assert PolicyDecision.organization.property.back_populates == "policy_decisions"
    assert PolicyDecision.run.property.back_populates == "policy_decisions"
    assert PolicyDecision.model.property.back_populates == "policy_decisions"
    assert PolicyDecision.audit_logs.property.back_populates == "policy_decision"
    assert Organization.policy_decisions.property.back_populates == "organization"
    assert EvalRun.policy_decisions.property.back_populates == "run"
    assert AIModel.policy_decisions.property.back_populates == "model"

    foreign_keys = {
        (fk.parent.name, fk.column.table.name, fk.column.name, fk.ondelete)
        for fk in table.foreign_keys
    }
    assert ("org_id", "organizations", "id", "CASCADE") in foreign_keys
    assert ("eval_run_id", "eval_runs", "id", "CASCADE") in foreign_keys
    assert ("model_id", "ai_models", "id", "RESTRICT") in foreign_keys

    unique_columns = _unique_constraint_columns(table)
    assert frozenset({"eval_run_id"}) in unique_columns

    assert table.c.metrics.default.is_callable
    assert table.c.gate_results.default.is_callable
    assert table.c.notes.default.arg == ""
    assert table.c.decided_at.nullable is False


def test_baseline_columns_defaults_constraints_and_relationships():
    table = Baseline.__table__
    columns = set(table.columns.keys())

    assert table.name == "baselines"
    assert {
        "id",
        "org_id",
        "eval_run_id",
        "model_id",
        "run_id",
        "model_name",
        "set_by",
        "reason",
        "metrics",
        "set_at",
        "created_at",
        "updated_at",
    } <= columns
    assert Baseline.organization.property.back_populates == "baselines"
    assert Baseline.run.property.back_populates == "baselines"
    assert Baseline.model.property.back_populates == "baselines"
    assert Baseline.audit_logs.property.back_populates == "baseline"
    assert Organization.baselines.property.back_populates == "organization"
    assert EvalRun.baselines.property.back_populates == "run"
    assert AIModel.baselines.property.back_populates == "model"

    foreign_keys = {
        (fk.parent.name, fk.column.table.name, fk.column.name, fk.ondelete)
        for fk in table.foreign_keys
    }
    assert ("org_id", "organizations", "id", "CASCADE") in foreign_keys
    assert ("eval_run_id", "eval_runs", "id", "RESTRICT") in foreign_keys
    assert ("model_id", "ai_models", "id", "RESTRICT") in foreign_keys

    unique_columns = _unique_constraint_columns(table)
    assert frozenset({"org_id", "model_id"}) in unique_columns

    assert table.c.set_by.default.arg == "system"
    assert table.c.reason.default.arg == ""
    assert table.c.metrics.default.is_callable
    assert table.c.set_at.nullable is False


def test_audit_log_columns_defaults_and_relationship_paths():
    table = AuditLog.__table__
    columns = set(table.columns.keys())

    assert table.name == "audit_logs"
    assert {
        "id",
        "org_id",
        "eval_run_id",
        "model_id",
        "policy_decision_id",
        "baseline_id",
        "action",
        "actor_id",
        "actor_type",
        "actor_email",
        "target_type",
        "target_id",
        "action_metadata",
        "occurred_at",
        "created_at",
        "updated_at",
    } <= columns
    assert AuditLog.organization.property.back_populates == "audit_logs"
    assert AuditLog.run.property.back_populates == "audit_logs"
    assert AuditLog.model.property.back_populates == "audit_logs"
    assert AuditLog.policy_decision.property.back_populates == "audit_logs"
    assert AuditLog.baseline.property.back_populates == "audit_logs"
    assert Organization.audit_logs.property.back_populates == "organization"
    assert EvalRun.audit_logs.property.back_populates == "run"
    assert AIModel.audit_logs.property.back_populates == "model"

    foreign_keys = {
        (fk.parent.name, fk.column.table.name, fk.column.name, fk.ondelete)
        for fk in table.foreign_keys
    }
    assert ("org_id", "organizations", "id", "CASCADE") in foreign_keys
    assert ("eval_run_id", "eval_runs", "id", "SET NULL") in foreign_keys
    assert ("model_id", "ai_models", "id", "SET NULL") in foreign_keys
    assert ("policy_decision_id", "policy_decisions", "id", "SET NULL") in foreign_keys
    assert ("baseline_id", "baselines", "id", "SET NULL") in foreign_keys

    assert table.c.action.nullable is False
    assert table.c.actor_type.default.arg == "system"
    assert table.c.target_type.nullable is False
    assert table.c.target_id.nullable is False
    assert table.c.action_metadata.default.is_callable
    assert table.c.occurred_at.nullable is False
