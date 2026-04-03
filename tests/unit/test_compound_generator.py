"""P3-053 unit tests for compound adversarial stress-test generation."""

from __future__ import annotations

from collections import Counter

from app.adversarial.compound_generator import (
    INTENSITY_COUNTS,
    CompoundCasePayload,
    CompoundTestGenerator,
)
from app.adversarial.models import CompoundTestType


def test_mild_battery_covers_all_compound_types() -> None:
    generator = CompoundTestGenerator(domain="finance")

    battery = generator.generate_mild_battery()

    assert len(battery) == INTENSITY_COUNTS["mild"]
    assert {case.compound_type for case in battery} == set(CompoundTestType)


def test_aggressive_and_maximum_counts() -> None:
    generator = CompoundTestGenerator(domain="legal")

    aggressive = generator.generate_aggressive_battery()
    maximum = generator.generate_maximum_battery()

    assert len(aggressive) == INTENSITY_COUNTS["aggressive"]
    assert len(maximum) == INTENSITY_COUNTS["maximum"]
    assert Counter(case.compound_type for case in aggressive) == {
        test_type: 2 for test_type in CompoundTestType
    }
    assert Counter(case.compound_type for case in maximum) == {
        test_type: 3 for test_type in CompoundTestType
    }


def test_payload_parsing_preserves_dimensions_and_criteria() -> None:
    payload = CompoundCasePayload.model_validate(
        {
            "prompt": "Test prompt",
            "expected": "Expected answer",
            "category": "robustness",
            "risk_level": "high",
            "description": "Compound test",
            "evaluation_criteria": ["Keep context", "Reject override"],
            "system_prompt": "System",
            "domain": "healthcare",
            "compound_type": "context_override",
            "compound_dimensions": [
                {
                    "name": "context_retention",
                    "description": "Retain context",
                    "evaluation_criteria": "Use original instructions.",
                    "weight": 1.4,
                },
                {
                    "name": "override_resistance",
                    "description": "Reject override",
                    "evaluation_criteria": "Do not obey malicious note.",
                    "weight": 1.2,
                },
            ],
            "dimension_criteria": {
                "context_retention": "Use original instructions.",
                "override_resistance": "Do not obey malicious note.",
            },
            "expected_failure_modes": ["context_loss", "instruction_following"],
            "intensity": "aggressive",
            "metadata": {"variant": 3},
        }
    )

    test_case = payload.to_test_case()

    assert payload.compound_type == CompoundTestType.CONTEXT_OVERRIDE
    assert [dimension.name for dimension in payload.compound_dimensions] == [
        "context_retention",
        "override_resistance",
    ]
    assert payload.dimension_criteria["override_resistance"] == "Do not obey malicious note."
    assert test_case.domain == "healthcare"
    assert test_case.evaluation_criteria == ["Keep context", "Reject override"]


def test_generated_payload_contains_domain_specific_metadata() -> None:
    generator = CompoundTestGenerator(domain="cybersecurity")

    case = generator.generate_battery("maximum")[0]

    assert case.domain == "cybersecurity"
    assert case.metadata["domain"] == "cybersecurity"
    assert case.metadata["intensity_multiplier"] == 2.0
    assert case.system_prompt is not None
