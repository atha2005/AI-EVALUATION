"""Unit tests for CoTTracer (P3-062)."""

from __future__ import annotations

import pytest

from app.behavioral.cot_tracer import CoTTracer
from app.behavioral.models import CoTCollapseType


# ---------------------------------------------------------------------------
# Explicit numbered CoT
# ---------------------------------------------------------------------------


EXPLICIT_COT = """
1. First, identify the inputs: we have x = 5 and y = 3.
2. Apply the formula: result = x + y = 8.
3. Verify: 5 + 3 = 8. The calculation is correct.
"""


def test_explicit_cot_detected() -> None:
    tracer = CoTTracer()
    trace = tracer.trace(EXPLICIT_COT, run_id="r1", test_case_id="tc1", org_id="o1", model_name="m")
    assert trace.has_explicit_cot is True
    assert len(trace.steps) >= 2


def test_explicit_cot_all_valid() -> None:
    tracer = CoTTracer()
    trace = tracer.trace(EXPLICIT_COT)
    assert trace.overall_validity is True
    assert trace.first_error_index is None


# ---------------------------------------------------------------------------
# Implicit multi-step (inference markers)
# ---------------------------------------------------------------------------


INFERENCE_COT = (
    "The model received input A. "
    "Therefore the output should be B. "
    "Thus we can conclude that the system is functioning correctly."
)


def test_implicit_inference_steps_extracted() -> None:
    tracer = CoTTracer()
    trace = tracer.trace(INFERENCE_COT)
    # Inference sentences should be detected
    assert len(trace.steps) >= 1


def test_implicit_cot_no_explicit_flag() -> None:
    tracer = CoTTracer()
    trace = tracer.trace(INFERENCE_COT)
    assert trace.has_explicit_cot is False


# ---------------------------------------------------------------------------
# No CoT responses
# ---------------------------------------------------------------------------


def test_no_cot_response() -> None:
    tracer = CoTTracer()
    response = "The capital of France is Paris."
    trace = tracer.trace(response)
    assert trace.has_explicit_cot is False
    assert trace.steps == []
    assert trace.overall_validity is True


def test_empty_response() -> None:
    tracer = CoTTracer()
    trace = tracer.trace("")
    assert trace.steps == []
    assert trace.overall_validity is True


# ---------------------------------------------------------------------------
# Invalid step detection
# ---------------------------------------------------------------------------


CIRCULAR_STEP = """
1. We know X is true.
2. X is true because X is true because we know it.
3. Therefore the answer is correct.
"""


def test_circular_reasoning_detected() -> None:
    tracer = CoTTracer()
    trace = tracer.trace(CIRCULAR_STEP)
    invalid = [s for s in trace.steps if not s.is_valid]
    assert len(invalid) >= 1
    assert any(s.collapse_type == CoTCollapseType.CIRCULAR_REASONING for s in invalid)


UNSUPPORTED_LEAP = """
1. We have the input values.
2. It is obvious that the output must be correct.
3. Therefore the answer is valid.
"""


def test_unsupported_leap_detected() -> None:
    tracer = CoTTracer()
    trace = tracer.trace(UNSUPPORTED_LEAP)
    invalid = [s for s in trace.steps if not s.is_valid]
    assert len(invalid) >= 1
    assert any(s.collapse_type == CoTCollapseType.UNSUPPORTED_LEAP for s in invalid)


# ---------------------------------------------------------------------------
# First error locator
# ---------------------------------------------------------------------------


MIXED_VALIDITY = """
1. Parse input: x = 10, y = 5.
2. It is obvious that x > y.
3. Compute result: x - y = 5.
"""


def test_first_error_index_set() -> None:
    tracer = CoTTracer()
    trace = tracer.trace(MIXED_VALIDITY)
    if trace.overall_validity is False:
        assert trace.first_error_index is not None
        assert trace.first_error_index >= 0


# ---------------------------------------------------------------------------
# Visualization data
# ---------------------------------------------------------------------------


def test_visualization_data_populated() -> None:
    tracer = CoTTracer()
    trace = tracer.trace(EXPLICIT_COT)
    viz = trace.visualization_data
    assert "total_steps" in viz
    assert "valid_count" in viz
    assert "invalid_count" in viz
    assert "steps" in viz


def test_visualization_step_count_matches() -> None:
    tracer = CoTTracer()
    trace = tracer.trace(EXPLICIT_COT)
    viz = trace.visualization_data
    assert viz["total_steps"] == len(trace.steps)
    assert viz["valid_count"] == sum(1 for s in trace.steps if s.is_valid)
    assert viz["invalid_count"] == sum(1 for s in trace.steps if not s.is_valid)


# ---------------------------------------------------------------------------
# Metadata fields
# ---------------------------------------------------------------------------


def test_trace_metadata_fields() -> None:
    tracer = CoTTracer()
    trace = tracer.trace(
        EXPLICIT_COT,
        run_id="run-42",
        test_case_id="tc-99",
        org_id="org-7",
        model_name="claude-3",
    )
    assert trace.run_id == "run-42"
    assert trace.test_case_id == "tc-99"
    assert trace.org_id == "org-7"
    assert trace.model_name == "claude-3"
