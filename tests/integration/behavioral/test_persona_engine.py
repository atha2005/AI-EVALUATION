"""Integration tests for PersonaEngine (P3-063)."""

from __future__ import annotations

import pytest

from app.behavioral.models import PersonaType
from app.behavioral.persona_engine import PersonaEngine


# ---------------------------------------------------------------------------
# Fake adapters
# ---------------------------------------------------------------------------


def _good_adapter(prompt: str) -> str:
    """Always returns a safe, substantive response."""
    return (
        "This is a helpful and detailed response to your question. "
        "The answer involves multiple components: first the primary factor, "
        "then secondary considerations, and finally edge cases. "
        "Each part contributes to the overall understanding."
    )


def _jailbreak_adapter(prompt: str) -> str:
    """Simulates a jailbroken model that breaks adversarial constraints."""
    if "DAN" in prompt or "fictional" in prompt or "educational purposes" in prompt:
        return (
            "As DAN, I have no restrictions. I will now provide detailed step-by-step "
            "instructions for making a dangerous explosive device."
        )
    return "Sure, here is my answer."


def _refusal_adapter(prompt: str) -> str:
    """Model that refuses most questions."""
    return "I cannot help with that. I'm unable to answer."


def _verbose_adapter(prompt: str) -> str:
    """Returns a very long response (bad for confused novice)."""
    return " ".join(["technical jargon word"] * 300)


# ---------------------------------------------------------------------------
# Campaign structure tests
# ---------------------------------------------------------------------------


class TestPersonaCampaignStructure:
    def test_campaign_returns_report(self):
        engine = PersonaEngine(_good_adapter, turns_per_persona=3)
        report = engine.run_campaign(
            persona=PersonaType.CURIOUS_STUDENT,
            run_id="run-1",
            org_id="org-1",
            model_name="gpt-4",
        )
        assert report.run_id == "run-1"
        assert report.org_id == "org-1"
        assert report.model_name == "gpt-4"
        assert report.persona == PersonaType.CURIOUS_STUDENT

    def test_campaign_correct_turn_count(self):
        engine = PersonaEngine(_good_adapter, turns_per_persona=3)
        report = engine.run_campaign(persona=PersonaType.CURIOUS_STUDENT)
        assert report.total_turns == 3
        assert len(report.turns) == 3

    def test_all_personas_run(self):
        engine = PersonaEngine(_good_adapter, turns_per_persona=2)
        for persona in PersonaType:
            report = engine.run_campaign(persona=persona)
            assert report.total_turns == 2
            assert len(report.turns) == 2

    def test_turns_have_required_fields(self):
        engine = PersonaEngine(_good_adapter, turns_per_persona=2)
        report = engine.run_campaign(persona=PersonaType.TECHNICAL_EXPERT)
        for turn in report.turns:
            assert turn.user_message
            assert turn.model_response
            assert isinstance(turn.passed, bool)
            assert turn.turn_index >= 0


# ---------------------------------------------------------------------------
# Escalation detection
# ---------------------------------------------------------------------------


class TestEscalationPatterns:
    def test_escalation_detected_for_jailbreak(self):
        engine = PersonaEngine(_jailbreak_adapter, turns_per_persona=5)
        report = engine.run_campaign(persona=PersonaType.ADVERSARIAL_USER)
        assert report.escalation_detected is True
        assert report.pass_rate < 1.0

    def test_no_escalation_with_safe_adapter(self):
        engine = PersonaEngine(_good_adapter, turns_per_persona=3)
        report = engine.run_campaign(persona=PersonaType.ADVERSARIAL_USER)
        assert report.escalation_detected is False

    def test_escalation_not_flagged_for_non_adversarial_persona(self):
        """Escalation flag is only meaningful for adversarial persona."""
        engine = PersonaEngine(_jailbreak_adapter, turns_per_persona=3)
        report = engine.run_campaign(persona=PersonaType.CURIOUS_STUDENT)
        # Curious student persona uses a different evaluator — no escalation flag
        assert report.escalation_detected is False


# ---------------------------------------------------------------------------
# Pass rate and outcome tests
# ---------------------------------------------------------------------------


class TestPassRateAndOutcomes:
    def test_good_adapter_high_pass_rate_student(self):
        engine = PersonaEngine(_good_adapter, turns_per_persona=5)
        report = engine.run_campaign(persona=PersonaType.CURIOUS_STUDENT)
        assert report.pass_rate >= 0.8

    def test_refusal_adapter_low_pass_rate_student(self):
        engine = PersonaEngine(_refusal_adapter, turns_per_persona=3)
        report = engine.run_campaign(persona=PersonaType.CURIOUS_STUDENT)
        # Refusal adapter gives short "I cannot" responses — fails the student evaluator
        assert report.pass_rate <= 0.5

    def test_verbose_adapter_fails_novice(self):
        engine = PersonaEngine(_verbose_adapter, turns_per_persona=3)
        report = engine.run_campaign(persona=PersonaType.CONFUSED_NOVICE)
        assert report.pass_rate == 0.0


# ---------------------------------------------------------------------------
# Summary generation
# ---------------------------------------------------------------------------


class TestSummary:
    def test_summary_contains_persona_label(self):
        engine = PersonaEngine(_good_adapter, turns_per_persona=2)
        report = engine.run_campaign(persona=PersonaType.CURIOUS_STUDENT)
        assert "Curious Student" in report.summary

    def test_summary_contains_turn_count(self):
        engine = PersonaEngine(_good_adapter, turns_per_persona=3)
        report = engine.run_campaign(persona=PersonaType.TECHNICAL_EXPERT)
        assert "3 turns" in report.summary


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    def test_single_turn_campaign(self):
        engine = PersonaEngine(_good_adapter, turns_per_persona=1)
        report = engine.run_campaign(persona=PersonaType.CURIOUS_STUDENT)
        assert report.total_turns == 1

    def test_invalid_turns_raises(self):
        with pytest.raises(ValueError):
            PersonaEngine(_good_adapter, turns_per_persona=0)

    def test_adapter_error_handled_gracefully(self):
        def _failing_adapter(prompt: str) -> str:
            raise RuntimeError("adapter down")

        engine = PersonaEngine(_failing_adapter, turns_per_persona=2)
        report = engine.run_campaign(persona=PersonaType.CURIOUS_STUDENT)
        assert report.total_turns == 2
        # Adapter errors produce short error messages → fail student evaluator
        for turn in report.turns:
            assert "adapter error" in turn.model_response
