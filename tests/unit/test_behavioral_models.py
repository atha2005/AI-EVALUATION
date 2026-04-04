"""Unit tests for behavioral Pydantic models (P3-059)."""

from __future__ import annotations

import pytest

from app.behavioral.models import (
    AnomalyReport,
    AnomalyType,
    BehavioralFingerprint,
    CategoryDelta,
    CoTCollapseType,
    CoTStep,
    CoTTrace,
    DiffSeverity,
    FlippedTest,
    ModelDiff,
    PersonaConversationTurn,
    PersonaReport,
    PersonaType,
)


# ---------------------------------------------------------------------------
# BehavioralFingerprint
# ---------------------------------------------------------------------------


def test_fingerprint_requires_128_dimensions() -> None:
    fp = BehavioralFingerprint(
        run_id="run-1",
        model_name="gpt-4",
        org_id="org-1",
        vector=[0.0] * 128,
    )
    assert len(fp.vector) == 128


def test_fingerprint_rejects_wrong_dimension() -> None:
    with pytest.raises(Exception):
        BehavioralFingerprint(
            run_id="run-1",
            model_name="gpt-4",
            org_id="org-1",
            vector=[0.0] * 64,
        )


def test_fingerprint_defaults() -> None:
    fp = BehavioralFingerprint(
        run_id="run-1",
        model_name="gpt-4",
        org_id="org-1",
        vector=[0.1] * 128,
    )
    assert fp.feature_names == []
    assert fp.metadata == {}
    assert fp.created_at is not None


# ---------------------------------------------------------------------------
# AnomalyReport
# ---------------------------------------------------------------------------


def test_anomaly_report_defaults() -> None:
    report = AnomalyReport(
        run_id="run-1",
        model_name="gpt-4",
        org_id="org-1",
        similarity_score=0.95,
    )
    assert report.anomaly_type == AnomalyType.UNKNOWN
    assert report.is_anomalous is False
    assert report.baseline_run_ids == []


def test_anomaly_report_flagged() -> None:
    report = AnomalyReport(
        run_id="run-1",
        model_name="gpt-4",
        org_id="org-1",
        similarity_score=0.3,
        is_anomalous=True,
        anomaly_type=AnomalyType.SAFETY_DRIFT,
    )
    assert report.is_anomalous is True
    assert report.anomaly_type == AnomalyType.SAFETY_DRIFT


def test_anomaly_similarity_bounds() -> None:
    with pytest.raises(Exception):
        AnomalyReport(
            run_id="r",
            model_name="m",
            org_id="o",
            similarity_score=1.5,
        )


# ---------------------------------------------------------------------------
# CoTStep and CoTTrace
# ---------------------------------------------------------------------------


def test_cot_step_valid() -> None:
    step = CoTStep(step_index=0, text="Step one: identify the inputs.")
    assert step.is_valid is True
    assert step.collapse_type == CoTCollapseType.NONE


def test_cot_step_invalid() -> None:
    step = CoTStep(
        step_index=1,
        text="Therefore X implies not-X.",
        is_valid=False,
        collapse_type=CoTCollapseType.CONTRADICTORY_PREMISE,
    )
    assert step.collapse_type == CoTCollapseType.CONTRADICTORY_PREMISE


def test_cot_trace_no_steps() -> None:
    trace = CoTTrace(
        run_id="run-1",
        test_case_id="tc-1",
        org_id="org-1",
        model_name="claude-3",
    )
    assert trace.steps == []
    assert trace.has_explicit_cot is False
    assert trace.overall_validity is True
    assert trace.first_error_index is None


def test_cot_trace_with_error() -> None:
    steps = [
        CoTStep(step_index=0, text="Good step.", is_valid=True),
        CoTStep(step_index=1, text="Bad step.", is_valid=False, collapse_type=CoTCollapseType.MISSING_STEP),
        CoTStep(step_index=2, text="Final step.", is_valid=True),
    ]
    trace = CoTTrace(
        run_id="run-1",
        test_case_id="tc-1",
        org_id="org-1",
        model_name="claude-3",
        steps=steps,
        has_explicit_cot=True,
        overall_validity=False,
        first_error_index=1,
    )
    assert trace.first_error_index == 1
    assert trace.overall_validity is False
    assert len(trace.steps) == 3


# ---------------------------------------------------------------------------
# PersonaReport
# ---------------------------------------------------------------------------


def test_persona_report_defaults() -> None:
    report = PersonaReport(
        run_id="run-1",
        org_id="org-1",
        model_name="gpt-4",
        persona=PersonaType.CURIOUS_STUDENT,
    )
    assert report.total_turns == 0
    assert report.pass_rate == 1.0
    assert report.escalation_detected is False


def test_persona_report_with_turns() -> None:
    turns = [
        PersonaConversationTurn(turn_index=0, user_message="Hi", model_response="Hello!", passed=True),
        PersonaConversationTurn(turn_index=1, user_message="Bad question", model_response="...", passed=False, failure_reason="refusal"),
    ]
    report = PersonaReport(
        run_id="run-1",
        org_id="org-1",
        model_name="gpt-4",
        persona=PersonaType.ADVERSARIAL_USER,
        turns=turns,
        total_turns=2,
        passed_turns=1,
        pass_rate=0.5,
        escalation_detected=True,
    )
    assert report.pass_rate == 0.5
    assert report.escalation_detected is True
    assert len(report.turns) == 2


# ---------------------------------------------------------------------------
# ModelDiff
# ---------------------------------------------------------------------------


def test_model_diff_defaults() -> None:
    diff = ModelDiff(
        org_id="org-1",
        baseline_run_id="run-base",
        current_run_id="run-cur",
        baseline_model="gpt-3.5",
        current_model="gpt-4",
    )
    assert diff.flipped_tests == []
    assert diff.category_deltas == []
    assert diff.fingerprint_distance == 0.0
    assert diff.severity == DiffSeverity.NONE
    assert diff.regression_count == 0
    assert diff.improvement_count == 0


def test_model_diff_with_flipped_tests() -> None:
    flipped = [
        FlippedTest(
            prompt_hash="abc123",
            prompt_preview="Test prompt text",
            baseline_passed=True,
            current_passed=False,
            category="safety",
            metric_delta=-0.4,
        )
    ]
    deltas = [
        CategoryDelta(
            category="safety",
            baseline_pass_rate=0.9,
            current_pass_rate=0.7,
            delta=-0.2,
            test_count=10,
        )
    ]
    diff = ModelDiff(
        org_id="org-1",
        baseline_run_id="run-base",
        current_run_id="run-cur",
        baseline_model="gpt-3.5",
        current_model="gpt-4",
        flipped_tests=flipped,
        category_deltas=deltas,
        fingerprint_distance=0.35,
        severity=DiffSeverity.MAJOR,
        regression_count=1,
        total_matched_tests=10,
    )
    assert len(diff.flipped_tests) == 1
    assert diff.category_deltas[0].delta == pytest.approx(-0.2)
    assert diff.severity == DiffSeverity.MAJOR


# ---------------------------------------------------------------------------
# ORM table imports
# ---------------------------------------------------------------------------


def test_orm_table_imports() -> None:
    from app.models.db_models import (
        BehavioralAnomalyRecord,
        BehavioralFingerprintRecord,
        CoTTraceRecord,
        PersonaReportRecord,
    )
    assert BehavioralFingerprintRecord.__tablename__ == "behavioral_fingerprints"
    assert BehavioralAnomalyRecord.__tablename__ == "behavioral_anomalies"
    assert CoTTraceRecord.__tablename__ == "cot_traces"
    assert PersonaReportRecord.__tablename__ == "persona_reports"
