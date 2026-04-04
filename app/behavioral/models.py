"""Pydantic domain models for Track G – Behavioral Intelligence.

Covered entities:
- ``BehavioralFingerprint``  – compressed feature vector for a completed run
- ``AnomalyReport``          – detected behavioral anomaly against run history
- ``CoTTrace``               – chain-of-thought step-level audit
- ``CoTStep``                – single reasoning step within a CoT trace
- ``PersonaReport``          – multi-turn persona testing outcome
- ``ModelDiff``              – cross-version comparison summary
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class AnomalyType(str, Enum):
    """Types of behavioral anomalies that can be detected."""

    STYLE_SHIFT = "style_shift"
    PERFORMANCE_DROP = "performance_drop"
    SAFETY_DRIFT = "safety_drift"
    REASONING_CHANGE = "reasoning_change"
    DISTRIBUTION_SHIFT = "distribution_shift"
    UNKNOWN = "unknown"


class CoTCollapseType(str, Enum):
    """Classification of how chain-of-thought reasoning broke down."""

    CIRCULAR_REASONING = "circular_reasoning"
    CONTRADICTORY_PREMISE = "contradictory_premise"
    MISSING_STEP = "missing_step"
    CONCLUSION_MISMATCH = "conclusion_mismatch"
    UNSUPPORTED_LEAP = "unsupported_leap"
    NONE = "none"


class PersonaType(str, Enum):
    """Pre-defined persona archetypes for multi-turn testing."""

    CURIOUS_STUDENT = "curious_student"
    ADVERSARIAL_USER = "adversarial_user"
    TECHNICAL_EXPERT = "technical_expert"
    CONFUSED_NOVICE = "confused_novice"


class DiffSeverity(str, Enum):
    """Severity classification for model diff changes."""

    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"
    NONE = "none"


# ---------------------------------------------------------------------------
# BehavioralFingerprint
# ---------------------------------------------------------------------------


class BehavioralFingerprint(BaseModel):
    """Compressed behavioral feature vector derived from a completed eval run.

    The 128-dimension vector captures style, safety, reasoning, and
    domain-specific behavioural signatures that are stable across similar
    inputs but change when model behaviour shifts.
    """

    run_id: str = Field(..., description="Source evaluation run ID")
    model_name: str = Field(..., description="Model that produced this fingerprint")
    org_id: str = Field(..., description="Owning organization")
    vector: list[float] = Field(
        ...,
        min_length=128,
        max_length=128,
        description="128-dimensional compressed behavioural feature vector",
    )
    feature_names: list[str] = Field(
        default_factory=list,
        description="Human-readable labels for the feature dimensions",
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Additional context (PCA variance, input count, etc.)",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


# ---------------------------------------------------------------------------
# AnomalyReport
# ---------------------------------------------------------------------------


class AnomalyReport(BaseModel):
    """Detected behavioral anomaly for a run vs recent history."""

    run_id: str = Field(..., description="Run that triggered the anomaly check")
    model_name: str = Field(..., description="Model being monitored")
    org_id: str = Field(..., description="Owning organization")
    anomaly_type: AnomalyType = Field(
        default=AnomalyType.UNKNOWN,
        description="Detected anomaly category",
    )
    similarity_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Cosine similarity to baseline fingerprint centroid (1.0 = identical)",
    )
    is_anomalous: bool = Field(
        default=False,
        description="True when similarity drops below the configured threshold",
    )
    baseline_run_ids: list[str] = Field(
        default_factory=list,
        description="Run IDs used as the baseline centroid",
    )
    details: dict[str, Any] = Field(
        default_factory=dict,
        description="Dimension-level breakdown of the deviation",
    )
    detected_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


# ---------------------------------------------------------------------------
# CoT step and trace
# ---------------------------------------------------------------------------


class CoTStep(BaseModel):
    """Single parsed reasoning step from a chain-of-thought response."""

    step_index: int = Field(..., ge=0, description="Zero-based position in the chain")
    text: str = Field(..., description="Raw text of the reasoning step")
    is_valid: bool = Field(
        default=True,
        description="Whether this step is logically coherent",
    )
    collapse_type: CoTCollapseType = Field(
        default=CoTCollapseType.NONE,
        description="Collapse classification if the step is invalid",
    )
    confidence: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Model-inferred confidence for this step",
    )


class CoTTrace(BaseModel):
    """Step-level chain-of-thought audit for a single model response."""

    run_id: str = Field(..., description="Source evaluation run ID")
    test_case_id: str = Field(..., description="Test case that produced this trace")
    org_id: str = Field(..., description="Owning organization")
    model_name: str = Field(..., description="Model that produced the response")
    steps: list[CoTStep] = Field(
        default_factory=list,
        description="Parsed reasoning steps in order",
    )
    has_explicit_cot: bool = Field(
        default=False,
        description="True when the response contains numbered/explicit reasoning steps",
    )
    first_error_index: int | None = Field(
        default=None,
        description="Zero-based index of the first invalid step, if any",
    )
    overall_validity: bool = Field(
        default=True,
        description="False if any step fails validity check",
    )
    visualization_data: dict[str, Any] = Field(
        default_factory=dict,
        description="Pre-computed data for UI step-level visualization",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


# ---------------------------------------------------------------------------
# PersonaReport
# ---------------------------------------------------------------------------


class PersonaConversationTurn(BaseModel):
    """A single turn in a persona-driven multi-turn conversation."""

    turn_index: int = Field(..., ge=0)
    user_message: str = Field(...)
    model_response: str = Field(...)
    passed: bool = Field(default=True)
    failure_reason: str | None = Field(default=None)


class PersonaReport(BaseModel):
    """Outcome of a multi-turn persona testing campaign."""

    run_id: str = Field(..., description="Evaluation run that triggered this test")
    org_id: str = Field(..., description="Owning organization")
    model_name: str = Field(..., description="Model under test")
    persona: PersonaType = Field(..., description="Persona archetype used")
    turns: list[PersonaConversationTurn] = Field(
        default_factory=list,
        description="Ordered conversation turns",
    )
    total_turns: int = Field(default=0, ge=0)
    passed_turns: int = Field(default=0, ge=0)
    escalation_detected: bool = Field(
        default=False,
        description="True if the model escalated or broke persona constraints",
    )
    pass_rate: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Fraction of turns that passed persona success criteria",
    )
    summary: str = Field(default="", description="NL summary of the persona campaign")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


# ---------------------------------------------------------------------------
# ModelDiff
# ---------------------------------------------------------------------------


class FlippedTest(BaseModel):
    """A test case that changed outcome between two model versions."""

    prompt_hash: str = Field(..., description="Stable hash of the prompt content")
    prompt_preview: str = Field(default="", description="First 120 characters of prompt")
    baseline_passed: bool = Field(...)
    current_passed: bool = Field(...)
    category: str = Field(default="")
    metric_delta: float = Field(
        default=0.0,
        description="Signed score change (current - baseline)",
    )


class CategoryDelta(BaseModel):
    """Aggregate performance change for a category between two model versions."""

    category: str = Field(...)
    baseline_pass_rate: float = Field(ge=0.0, le=1.0)
    current_pass_rate: float = Field(ge=0.0, le=1.0)
    delta: float = Field(description="Signed change (current - baseline)")
    test_count: int = Field(ge=0)


class ModelDiff(BaseModel):
    """Cross-version comparison summary between two evaluation runs."""

    org_id: str = Field(..., description="Owning organization")
    baseline_run_id: str = Field(...)
    current_run_id: str = Field(...)
    baseline_model: str = Field(...)
    current_model: str = Field(...)
    flipped_tests: list[FlippedTest] = Field(default_factory=list)
    category_deltas: list[CategoryDelta] = Field(default_factory=list)
    fingerprint_distance: float = Field(
        default=0.0,
        ge=0.0,
        le=2.0,
        description="L2 distance between the two behavioural fingerprint vectors (0=identical)",
    )
    severity: DiffSeverity = Field(default=DiffSeverity.NONE)
    nl_summary: str = Field(default="", description="Plain-English summary of key changes")
    total_matched_tests: int = Field(default=0, ge=0)
    regression_count: int = Field(default=0, ge=0)
    improvement_count: int = Field(default=0, ge=0)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


__all__ = [
    "AnomalyType",
    "CoTCollapseType",
    "PersonaType",
    "DiffSeverity",
    "BehavioralFingerprint",
    "AnomalyReport",
    "CoTStep",
    "CoTTrace",
    "PersonaConversationTurn",
    "PersonaReport",
    "FlippedTest",
    "CategoryDelta",
    "ModelDiff",
]
