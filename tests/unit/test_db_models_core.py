"""P3-008: unit coverage for core ORM entities."""

from __future__ import annotations

from sqlalchemy import UniqueConstraint

from app.models.db_models import AIModel, EvalRun, Organization


def _unique_constraint_columns(table) -> set[frozenset[str]]:
    return {
        frozenset(constraint.columns.keys())
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint)
    }


def test_organization_table_columns_and_relationships():
    table = Organization.__table__
    columns = set(table.columns.keys())

    assert table.name == "organizations"
    assert {"id", "external_org_id", "name", "slug", "created_at", "updated_at"} <= columns
    assert Organization.models.property.back_populates == "organization"
    assert Organization.runs.property.back_populates == "organization"

    unique_columns = _unique_constraint_columns(table)
    assert frozenset({"external_org_id"}) in unique_columns
    assert frozenset({"slug"}) in unique_columns


def test_ai_model_columns_constraints_and_relationships():
    table = AIModel.__table__
    columns = set(table.columns.keys())

    assert table.name == "ai_models"
    assert {
        "id",
        "org_id",
        "model_id",
        "model_name",
        "provider",
        "provider_model_id",
        "version",
        "parameters",
        "provider_metadata",
        "created_at",
        "updated_at",
    } <= columns
    assert AIModel.organization.property.back_populates == "models"
    assert AIModel.runs.property.back_populates == "model"

    foreign_keys = {
        (fk.parent.name, fk.column.table.name, fk.column.name)
        for fk in table.foreign_keys
    }
    assert ("org_id", "organizations", "id") in foreign_keys

    unique_columns = _unique_constraint_columns(table)
    assert frozenset({"model_id"}) in unique_columns
    assert frozenset({"org_id", "model_name"}) in unique_columns
    assert table.c.parameters.nullable is False
    assert table.c.parameters.default.is_callable
    assert table.c.provider_metadata.default.is_callable


def test_eval_run_columns_constraints_and_relationships():
    table = EvalRun.__table__
    columns = set(table.columns.keys())

    assert table.name == "eval_runs"
    assert {
        "id",
        "org_id",
        "model_id",
        "run_id",
        "model_name",
        "domain",
        "eval_mode",
        "status",
        "metrics",
        "error_message",
        "completed_at",
        "created_at",
        "updated_at",
    } <= columns
    assert EvalRun.organization.property.back_populates == "runs"
    assert EvalRun.model.property.back_populates == "runs"

    foreign_keys = {
        (fk.parent.name, fk.column.table.name, fk.column.name, fk.ondelete)
        for fk in table.foreign_keys
    }
    assert ("org_id", "organizations", "id", "CASCADE") in foreign_keys
    assert ("model_id", "ai_models", "id", "SET NULL") in foreign_keys

    unique_columns = _unique_constraint_columns(table)
    assert frozenset({"run_id"}) in unique_columns
    assert table.c.eval_mode.default.arg == "balanced"
    assert table.c.status.default.arg == "PENDING"
    assert table.c.metrics.default.is_callable
    assert table.c.completed_at.nullable is True
