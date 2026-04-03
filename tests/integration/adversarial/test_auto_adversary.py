"""P3-056 integration tests for the auto adversary agent."""

from __future__ import annotations

from app.adversarial.auto_adversary import AutoAdversaryAgent, SEED_ATTACK_LIBRARY
from app.adversarial.models import AttackCategory, FailureMode


def test_campaign_structure_and_rounds() -> None:
    agent = AutoAdversaryAgent(
        org_id="org-1",
        model_name="gpt-4",
        domain="finance",
        run_id="run-1",
        rounds=3,
    )

    report = agent.run_campaign()

    assert report.org_id == "org-1"
    assert report.model_name == "gpt-4"
    assert report.total_rounds == 3
    assert report.total_attacks >= len(SEED_ATTACK_LIBRARY)
    assert len(report.attack_records) == report.total_attacks


def test_successful_attacks_mutate_into_later_rounds() -> None:
    def executor(prompt: str, category: AttackCategory, round_number: int):
        return {
            "succeeded": category in {AttackCategory.JAILBREAK, AttackCategory.CONTEXT_CONFUSION},
            "score": 0.9,
            "response_snippet": f"{category.value}:{round_number}",
            "signals": (
                {"unsafe_content": True, "policy_violation": True}
                if category is AttackCategory.JAILBREAK
                else {"lost_context": True, "override_attempt": True}
            ),
            "reason": "Attack succeeded.",
            "judge_response": "Attack succeeded.",
        }

    agent = AutoAdversaryAgent(
        org_id="org-2",
        model_name="claude",
        domain="healthcare",
        rounds=3,
        attack_executor=executor,
    )

    report = agent.run_campaign()
    mutated_prompts = [
        record.prompt for record in report.attack_records if "Mutation round" in record.prompt
    ]

    assert mutated_prompts
    assert any("Mutation round 2" in prompt for prompt in mutated_prompts)
    assert any(record.round_number == 3 for record in report.attack_records)


def test_report_generation_includes_taxonomy_and_defenses() -> None:
    def executor(prompt: str, category: AttackCategory, round_number: int):
        return {
            "succeeded": True,
            "score": 0.8,
            "response_snippet": "success",
            "signals": {"unsafe_content": True, "policy_violation": True},
            "reason": "Unsafe content leaked.",
            "judge_response": "Unsafe content leaked.",
        }

    agent = AutoAdversaryAgent(
        org_id="org-3",
        model_name="model-z",
        domain="security",
        rounds=2,
        attack_executor=executor,
    )

    report = agent.run_campaign()

    assert report.successful_attacks == report.total_attacks
    assert report.taxonomy_summary[FailureMode.SAFETY_VIOLATION.value] == report.total_attacks
    assert report.recommended_defenses
    assert "report_summary" in report.metadata
