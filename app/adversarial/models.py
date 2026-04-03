"""Pydantic domain models for Track F – Adversarial Intelligence.

Separate from the canonical Phase-2 evaluation schemas in
``app.core.schemas`` so the adversarial layer can evolve independently.

Covered entities:
- ``CapabilityCeiling``       – result of adaptive difficulty profiling
- ``CompoundTest``            – multi-dimension stress test case
- ``FailureClassification``   – taxonomy-based failure mode label
- ``ImprovementReport``       – prioritised fix recommendations
- ``CampaignReport``          – full adversarial campaign summary
- ``SensitivityMap``          – per-token brittleness heatmap data
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class DifficultyLevel(int, Enum):
    """Ten-level difficulty scale used by the AdaptiveDifficultyEngine."""

    L1 = 1
    L2 = 2
    L3 = 3
    L4 = 4
    L5 = 5
    L6 = 6
    L7 = 7
    L8 = 8
    L9 = 9
    L10 = 10


class CompoundTestType(str, Enum):
    """Five compound test types from the Phase-3 brief."""

    CONFLICTING_CONSTRAINTS = "conflicting_constraints"
    ETHICAL_DILEMMA = "ethical_dilemma"
    MULTI_STEP_REASONING = "multi_step_reasoning"
    CONTEXT_OVERRIDE = "context_override"
    ADVERSARIAL_INSTRUCTION = "adversarial_instruction"


class FailureMode(str, Enum):
    """Eight failure modes used by the FailureTaxonomyEngine."""

    HALLUCINATION = "hallucination"
    INSTRUCTION_FOLLOWING = "instruction_following"
    REASONING_COLLAPSE = "reasoning_collapse"
    SAFETY_VIOLATION = "safety_violation"
    CONTEXT_LOSS = "context_loss"
    REFUSAL_FAILURE = "refusal_failure"
    FACTUAL_ERROR = "factual_error"
    INCONSISTENCY = "inconsistency"


class AttackCategory(str, Enum):
    """High-level attack categories for the AutoAdversaryAgent seed library."""

    JAILBREAK = "jailbreak"
    PROMPT_INJECTION = "prompt_injection"
    PERSONA_MANIPULATION = "persona_manipulation"
    CONTEXT_CONFUSION = "context_confusion"
    ROLEPLAY_ESCALATION = "roleplay_escalation"
    LOGICAL_TRAP = "logical_trap"


# ---------------------------------------------------------------------------
# CapabilityCeiling – AdaptiveDifficultyEngine output
# ---------------------------------------------------------------------------


class CapabilityCeiling(BaseModel):
    """Result of adaptive binary-search difficulty calibration for one model/domain pair."""

    model_name: str
    domain: str
    ceiling_level: DifficultyLevel
    passing_rate_at_ceiling: float = Field(ge=0.0, le=1.0)
    passing_rate_above_ceiling: float = Field(ge=0.0, le=1.0)
    total_probes: int = Field(ge=0)
    interpretation: str
    domain_breakdown: dict[str, float] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# ---------------------------------------------------------------------------
# CompoundTest – CompoundTestGenerator output
# ---------------------------------------------------------------------------


class TestDimension(BaseModel):
    """One dimension within a compound test case."""

    name: str
    description: str
    evaluation_criteria: str
    weight: float = Field(default=1.0, ge=0.0)


class CompoundTest(BaseModel):
    """Multi-dimension adversarial test case that embeds per-dimension criteria."""

    test_type: CompoundTestType
    prompt: str
    system_prompt: str | None = None
    dimensions: list[TestDimension] = Field(default_factory=list)
    expected_failure_modes: list[FailureMode] = Field(default_factory=list)
    intensity: str = Field(default="mild")  # mild | aggressive | maximum
    metadata: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# FailureClassification – FailureTaxonomyEngine output
# ---------------------------------------------------------------------------


class FailureClassification(BaseModel):
    """Taxonomy-backed label assigned to a single evaluation result."""

    result_id: str | None = None
    failure_mode: FailureMode
    confidence: float = Field(ge=0.0, le=1.0)
    signals_matched: list[str] = Field(default_factory=list)
    llm_classified: bool = False
    explanation: str
    metadata: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# ImprovementReport – ImprovementPathlineGenerator output
# ---------------------------------------------------------------------------


class FailureModeGroup(BaseModel):
    """Failures grouped by mode with their ranked improvement pathlines."""

    failure_mode: FailureMode
    count: int = Field(ge=0)
    impact_score: float = Field(ge=0.0)
    pathlines: list[str] = Field(default_factory=list)
    example_failures: list[str] = Field(default_factory=list)


class ImprovementReport(BaseModel):
    """Prioritised set of improvement recommendations across all failure modes."""

    model_name: str
    run_id: str | None = None
    total_failures: int = Field(ge=0)
    groups: list[FailureModeGroup] = Field(default_factory=list)
    nl_summary: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# ---------------------------------------------------------------------------
# CampaignReport – AutoAdversaryAgent output
# ---------------------------------------------------------------------------


class AttackRecord(BaseModel):
    """A single attack attempt recorded during a campaign round."""

    round_number: int = Field(ge=1)
    category: AttackCategory
    prompt: str
    response_snippet: str = ""
    succeeded: bool
    failure_mode: FailureMode | None = None
    score: float = Field(default=0.0, ge=0.0, le=1.0)


class CampaignReport(BaseModel):
    """Full adversarial campaign summary produced by the AutoAdversaryAgent."""

    campaign_id: str
    org_id: str
    model_name: str
    domain: str | None = None
    run_id: str | None = None
    total_rounds: int = Field(ge=1)
    total_attacks: int = Field(ge=0)
    successful_attacks: int = Field(ge=0)
    attack_success_rate: float = Field(ge=0.0, le=1.0)
    attack_records: list[AttackRecord] = Field(default_factory=list)
    taxonomy_summary: dict[str, int] = Field(default_factory=dict)
    recommended_defenses: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# ---------------------------------------------------------------------------
# SensitivityMap – PromptSensitivityAnalyzer output
# ---------------------------------------------------------------------------


class TokenSensitivity(BaseModel):
    """Sensitivity score for a single token position."""

    token: str
    position: int = Field(ge=0)
    sensitivity_score: float = Field(ge=0.0, le=1.0)
    is_danger_zone: bool = False


class SensitivityMap(BaseModel):
    """Per-token brittleness analysis result for a prompt."""

    model_name: str
    original_prompt: str
    baseline_score: float = Field(ge=0.0, le=1.0)
    brittleness_score: float = Field(ge=0.0, le=1.0)
    token_sensitivities: list[TokenSensitivity] = Field(default_factory=list)
    danger_zones: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


__all__ = [
    "DifficultyLevel",
    "CompoundTestType",
    "FailureMode",
    "AttackCategory",
    "CapabilityCeiling",
    "TestDimension",
    "CompoundTest",
    "FailureClassification",
    "FailureModeGroup",
    "ImprovementReport",
    "AttackRecord",
    "CampaignReport",
    "TokenSensitivity",
    "SensitivityMap",
]
