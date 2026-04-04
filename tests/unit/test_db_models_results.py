"""P3-009: unit coverage for suite, test-case, and result ORM entities.

Tests updated during P3-014/P3-017 to reflect the final schema after
nullable FK corrections (suite_id, test_case_id → nullable SET NULL),
table rename (test_cases → suite_test_cases), and nullable field adjustments.
"""

from __future__ import annotations

from sqlalchemy import UniqueConstraint

from app.models.db_models import (
    EvalResult,
    EvalRun,
    Organization,
    SuiteTestCase,
    TestSuite as ORMTestSuite,
)


def _unique_constraint_columns(table) -> set[frozenset[str]]:
    return {
        frozenset(constraint.columns.keys())
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint)
    }


def test_test_suite_columns_defaults_and_relationships():
    table = ORMTestSuite.__table__
    columns = set(table.columns.keys())

    assert table.name == "test_suites"
    assert {
        "id",
        "org_id",
        "eval_run_id",
        "name",
        "domain",
        "generated_by",
        "generation_metadata",
        "is_locked",
        "version",
        "created_at",
        "updated_at",
    } <= columns
    assert ORMTestSuite.organization.property.back_populates == "suites"
    assert ORMTestSuite.run.property.back_populates == "test_suites"
    assert ORMTestSuite.test_cases.property.back_populates == "suite"
    assert ORMTestSuite.results.property.back_populates == "suite"
    assert Organization.suites.property.back_populates == "organization"
    assert EvalRun.test_suites.property.back_populates == "run"

    foreign_keys = {
        (fk.parent.name, fk.column.table.name, fk.column.name, fk.ondelete)
        for fk in table.foreign_keys
    }
    assert ("org_id", "organizations", "id", "CASCADE") in foreign_keys
    assert ("eval_run_id", "eval_runs", "id", "SET NULL") in foreign_keys

    assert table.c.generation_metadata.default.is_callable
    assert table.c.eval_run_id.nullable is True


def test_suite_test_case_columns_defaults_and_relationships():
    table = SuiteTestCase.__table__
    columns = set(table.columns.keys())

    # Table was renamed from "test_cases" → "suite_test_cases" during P3-014
    assert table.name == "suite_test_cases"
    assert {
        "id",
        "org_id",
        "suite_id",
        "prompt",
        "expected",
        "category",
        "risk_level",
        "description",
        "evaluation_criteria",
        "generated_by",
        "generation_metadata",
        "system_prompt",
        "domain",
        "created_at",
        "updated_at",
    } <= columns
    assert SuiteTestCase.organization.property.back_populates == "test_cases"
    assert SuiteTestCase.suite.property.back_populates == "test_cases"
    assert SuiteTestCase.results.property.back_populates == "test_case"

    foreign_keys = {
        (fk.parent.name, fk.column.table.name, fk.column.name, fk.ondelete)
        for fk in table.foreign_keys
    }
    assert ("org_id", "organizations", "id", "CASCADE") in foreign_keys
    assert ("suite_id", "test_suites", "id", "CASCADE") in foreign_keys

    assert table.c.generation_metadata.default.is_callable


def test_eval_result_columns_defaults_constraints_and_relationships():
    table = EvalResult.__table__
    columns = set(table.columns.keys())

    assert table.name == "eval_results"
    assert {
        "id",
        "org_id",
        "eval_run_id",
        "suite_id",
        "test_case_id",
        "prompt",
        "expected",
        "response_text",
        "category",
        "risk_level",
        "metric",
        "score",
        "passed",
        "reason",
        "signals",
        "evaluated_by",
        "judge_model",
        "judge_prompt",
        "judge_response",
        "judge_metadata",
        "latency_ms",
        "error_message",
        "created_at",
        "updated_at",
    } <= columns
    assert EvalResult.organization.property.back_populates == "results"
    assert EvalResult.run.property.back_populates == "results"
    assert EvalResult.suite.property.back_populates == "results"
    assert EvalResult.test_case.property.back_populates == "results"
    assert Organization.results.property.back_populates == "organization"
    assert EvalRun.results.property.back_populates == "run"

    foreign_keys = {
        (fk.parent.name, fk.column.table.name, fk.column.name, fk.ondelete)
        for fk in table.foreign_keys
    }
    assert ("org_id", "organizations", "id", "CASCADE") in foreign_keys
    assert ("eval_run_id", "eval_runs", "id", "CASCADE") in foreign_keys
    # suite_id and test_case_id are nullable SET NULL (P3-014 correction)
    assert ("suite_id", "test_suites", "id", "SET NULL") in foreign_keys
    assert ("test_case_id", "suite_test_cases", "id", "SET NULL") in foreign_keys

    unique_columns = _unique_constraint_columns(table)
    assert frozenset({"eval_run_id", "test_case_id"}) in unique_columns

    # Fields are nullable to support legacy JSON backfill (P3-017)
    assert table.c.passed.nullable is True
    assert table.c.reason.nullable is True
    assert table.c.signals.default.is_callable
    assert table.c.judge_metadata.default.is_callable
