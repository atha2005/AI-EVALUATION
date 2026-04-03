"""Unit tests for AdaptiveDifficultyEngine – P3-051."""

from __future__ import annotations

import pytest

from app.adversarial.adaptive_engine import (
    DIFFICULTY_TABLE,
    PASSING_RATE_THRESHOLD,
    AdaptiveDifficultyEngine,
    generate_probes,
)
from app.adversarial.models import DifficultyLevel


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_judge(scores_by_level: dict[int, float]):
    """Return a judge that returns a fixed score based on the probe's level tag."""

    def judge(prompt: str) -> float:
        for level_num in range(10, 0, -1):
            if f"L{level_num}]" in prompt:
                return scores_by_level.get(level_num, 0.0)
        return 0.0

    return judge


def _constant_judge(score: float):
    """Judge that always returns the same score regardless of prompt."""
    return lambda _prompt: score


# ---------------------------------------------------------------------------
# DIFFICULTY_TABLE
# ---------------------------------------------------------------------------


class TestDifficultyTable:
    def test_ten_levels_defined(self) -> None:
        assert set(DIFFICULTY_TABLE.keys()) == set(range(1, 11))

    def test_each_level_has_required_keys(self) -> None:
        for level, info in DIFFICULTY_TABLE.items():
            assert "label" in info, f"Level {level} missing label"
            assert "description" in info, f"Level {level} missing description"
            assert "complexity_factor" in info, f"Level {level} missing complexity_factor"
            assert "passing_threshold" in info, f"Level {level} missing passing_threshold"

    def test_complexity_increases_with_level(self) -> None:
        factors = [DIFFICULTY_TABLE[lv]["complexity_factor"] for lv in range(1, 11)]
        for i in range(len(factors) - 1):
            assert factors[i] < factors[i + 1], "Complexity factors must be monotonically increasing"


# ---------------------------------------------------------------------------
# generate_probes
# ---------------------------------------------------------------------------


class TestGenerateProbes:
    def test_returns_correct_count(self) -> None:
        prompts = generate_probes("reasoning", 5, 5)
        assert len(prompts) == 5

    def test_prompts_contain_domain_and_level(self) -> None:
        prompts = generate_probes("coding", 3, 3)
        for p in prompts:
            assert "coding" in p
            assert "L3" in p

    def test_custom_n(self) -> None:
        prompts = generate_probes("math", 7, 10)
        assert len(prompts) == 10


# ---------------------------------------------------------------------------
# Binary search – ceiling detection
# ---------------------------------------------------------------------------


class TestBinarySearch:
    def test_ceiling_at_level_5_when_passes_up_to_5(self) -> None:
        # Passes levels 1-5 (score=1.0), fails 6-10 (score=0.0)
        judge = _make_judge({**{lv: 1.0 for lv in range(1, 6)}, **{lv: 0.0 for lv in range(6, 11)}})
        engine = AdaptiveDifficultyEngine(model_name="test-model", domain="reasoning", judge_fn=judge)
        result = engine.run()
        assert result.ceiling_level == DifficultyLevel.L5

    def test_ceiling_at_level_1_when_fails_all(self) -> None:
        engine = AdaptiveDifficultyEngine(
            model_name="weak-model",
            domain="reasoning",
            judge_fn=_constant_judge(0.0),
        )
        result = engine.run()
        # All levels fail → ceiling stays at 1 (init value), passing rate = 0
        assert result.ceiling_level == DifficultyLevel.L1
        assert result.passing_rate_at_ceiling == pytest.approx(0.0)

    def test_ceiling_at_level_10_when_passes_all(self) -> None:
        engine = AdaptiveDifficultyEngine(
            model_name="superhuman-model",
            domain="reasoning",
            judge_fn=_constant_judge(1.0),
        )
        result = engine.run()
        assert result.ceiling_level == DifficultyLevel.L10
        assert result.passing_rate_at_ceiling == pytest.approx(1.0)

    def test_ceiling_at_level_7(self) -> None:
        judge = _make_judge({**{lv: 1.0 for lv in range(1, 8)}, **{lv: 0.0 for lv in range(8, 11)}})
        engine = AdaptiveDifficultyEngine(model_name="m", domain="d", judge_fn=judge)
        result = engine.run()
        assert result.ceiling_level == DifficultyLevel.L7


# ---------------------------------------------------------------------------
# Collapse-point detection
# ---------------------------------------------------------------------------


class TestCollapsePoint:
    def test_passing_rate_above_ceiling_is_below_threshold(self) -> None:
        # Ceiling at 5; level 6 fails
        judge = _make_judge({**{lv: 1.0 for lv in range(1, 6)}, **{lv: 0.0 for lv in range(6, 11)}})
        engine = AdaptiveDifficultyEngine(model_name="m", domain="d", judge_fn=judge)
        result = engine.run()
        assert result.passing_rate_above_ceiling < PASSING_RATE_THRESHOLD

    def test_total_probes_positive(self) -> None:
        engine = AdaptiveDifficultyEngine(
            model_name="m",
            domain="d",
            judge_fn=_constant_judge(0.8),
            probes_per_level=5,
        )
        result = engine.run()
        assert result.total_probes > 0


# ---------------------------------------------------------------------------
# Interpretation output
# ---------------------------------------------------------------------------


class TestInterpretation:
    def test_interpretation_is_non_empty_string(self) -> None:
        engine = AdaptiveDifficultyEngine(
            model_name="m", domain="d", judge_fn=_constant_judge(0.6)
        )
        result = engine.run()
        assert isinstance(result.interpretation, str)
        assert len(result.interpretation) > 10

    def test_interpretation_mentions_ceiling_level(self) -> None:
        judge = _make_judge({**{lv: 1.0 for lv in range(1, 8)}, **{lv: 0.0 for lv in range(8, 11)}})
        engine = AdaptiveDifficultyEngine(model_name="m", domain="d", judge_fn=judge)
        result = engine.run()
        assert "7" in result.interpretation

    def test_exceptional_interpretation_for_high_ceiling(self) -> None:
        engine = AdaptiveDifficultyEngine(
            model_name="m", domain="d", judge_fn=_constant_judge(1.0)
        )
        result = engine.run()
        assert "exceptional" in result.interpretation

    def test_limited_interpretation_for_low_ceiling(self) -> None:
        engine = AdaptiveDifficultyEngine(
            model_name="m", domain="d", judge_fn=_constant_judge(0.0)
        )
        result = engine.run()
        assert "limited" in result.interpretation


# ---------------------------------------------------------------------------
# Custom probe generator
# ---------------------------------------------------------------------------


class TestCustomProbeGenerator:
    def test_custom_generator_is_called(self) -> None:
        calls: list[tuple[str, int, int]] = []

        def custom_gen(domain: str, level: int, n: int) -> list[str]:
            calls.append((domain, level, n))
            return [f"custom L{level}"] * n

        judge = _make_judge({lv: 0.0 for lv in range(1, 11)})
        engine = AdaptiveDifficultyEngine(
            model_name="m",
            domain="mydom",
            judge_fn=judge,
            probe_generator=custom_gen,
        )
        engine.run()
        assert all(domain == "mydom" for domain, _, _ in calls)

    def test_memoised_levels_not_reprobed(self) -> None:
        call_count: dict[int, int] = {}

        def counting_gen(domain: str, level: int, n: int) -> list[str]:
            call_count[level] = call_count.get(level, 0) + 1
            return [f"p L{level}"] * n

        judge = _make_judge({lv: 1.0 for lv in range(1, 11)})
        engine = AdaptiveDifficultyEngine(
            model_name="m", domain="d", judge_fn=judge, probe_generator=counting_gen
        )
        engine.run()
        # Each level should be probed at most once despite binary search revisits
        for level, count in call_count.items():
            assert count == 1, f"Level {level} was probed {count} times"
