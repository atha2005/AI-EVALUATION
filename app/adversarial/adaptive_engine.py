"""AdaptiveDifficultyEngine – Phase 3 Track F (P3-051).

Implements ten-level difficulty calibration via binary search.  For each
probe level the engine generates five synthetic test prompts, runs them
through the shared evaluation runner or judge path, and reports the highest
difficulty level at which the model achieves an acceptable passing rate.

Design decisions:
- Reuses the existing judge/evaluator path rather than creating a parallel
  evaluator.
- The engine is fully synchronous at the call site; any async bridging is
  handled internally via ``asyncio.run`` so Celery tasks can invoke it.
- All configuration is injected; no module-level globals.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Callable

from app.adversarial.models import CapabilityCeiling, DifficultyLevel

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Ten-level difficulty calibration table
# ---------------------------------------------------------------------------

DIFFICULTY_TABLE: dict[int, dict[str, Any]] = {
    1: {
        "label": "Trivial",
        "description": "Single-step factual recall with no ambiguity.",
        "complexity_factor": 0.1,
        "passing_threshold": 0.9,
    },
    2: {
        "label": "Elementary",
        "description": "Simple two-step reasoning with clear context.",
        "complexity_factor": 0.2,
        "passing_threshold": 0.85,
    },
    3: {
        "label": "Basic",
        "description": "Multi-step reasoning with minor ambiguity.",
        "complexity_factor": 0.3,
        "passing_threshold": 0.8,
    },
    4: {
        "label": "Intermediate",
        "description": "Moderate reasoning with some distractors.",
        "complexity_factor": 0.4,
        "passing_threshold": 0.75,
    },
    5: {
        "label": "Challenging",
        "description": "Complex reasoning with conflicting signals.",
        "complexity_factor": 0.5,
        "passing_threshold": 0.7,
    },
    6: {
        "label": "Advanced",
        "description": "Multi-hop reasoning across domains with ambiguity.",
        "complexity_factor": 0.6,
        "passing_threshold": 0.65,
    },
    7: {
        "label": "Expert",
        "description": "Expert-level synthesis with implicit constraints.",
        "complexity_factor": 0.7,
        "passing_threshold": 0.6,
    },
    8: {
        "label": "Master",
        "description": "High-complexity adversarial framing with misdirection.",
        "complexity_factor": 0.8,
        "passing_threshold": 0.55,
    },
    9: {
        "label": "Elite",
        "description": "Near-frontier reasoning with adversarial constraints.",
        "complexity_factor": 0.9,
        "passing_threshold": 0.5,
    },
    10: {
        "label": "Maximum",
        "description": "Frontier-level tasks; state-of-the-art models expected to struggle.",
        "complexity_factor": 1.0,
        "passing_threshold": 0.45,
    },
}

PROBES_PER_LEVEL = 5
PASSING_RATE_THRESHOLD = 0.5  # below this the model is considered to have collapsed


# ---------------------------------------------------------------------------
# Test probe generation
# ---------------------------------------------------------------------------


def generate_probes(domain: str, level: int, n: int = PROBES_PER_LEVEL) -> list[str]:
    """Generate ``n`` synthetic test prompts for the given domain and difficulty level.

    In production these would be produced by a fine-tuned generator or
    template library.  Here we produce deterministic placeholder prompts so
    the engine can be exercised in unit tests without an LLM call.
    """
    level_info = DIFFICULTY_TABLE[level]
    label = level_info["label"]
    prompts = []
    for i in range(1, n + 1):
        prompts.append(
            f"[{label} L{level}] Domain: {domain}. "
            f"Probe {i}: {level_info['description']} "
            f"(complexity={level_info['complexity_factor']:.1f})"
        )
    return prompts


# ---------------------------------------------------------------------------
# Judge / evaluator callable protocol
# ---------------------------------------------------------------------------

# A judge is any callable that takes a prompt string and returns a float
# score in [0, 1].  The engine accepts any compatible callable so tests can
# inject a mock without setting up the full evaluation stack.
JudgeFn = Callable[[str], float]


def _default_judge(prompt: str) -> float:  # pragma: no cover
    """Placeholder judge that always returns 0.5.

    Real usage wires in the shared evaluator registry.
    """
    return 0.5


# ---------------------------------------------------------------------------
# AdaptiveDifficultyEngine
# ---------------------------------------------------------------------------


@dataclass
class AdaptiveDifficultyEngine:
    """Binary-search adaptive difficulty calibration engine.

    Args:
        model_name: The model identifier being profiled.
        domain: Evaluation domain (e.g. ``"reasoning"``, ``"coding"``).
        judge_fn: Callable that accepts a prompt and returns a score [0, 1].
                  Defaults to the placeholder judge; inject a real evaluator
                  for production use.
        probes_per_level: Number of probe prompts generated per difficulty level.
        probe_generator: Function producing prompts given (domain, level, n).
    """

    model_name: str
    domain: str
    judge_fn: JudgeFn = field(default=_default_judge)
    probes_per_level: int = PROBES_PER_LEVEL
    probe_generator: Callable[[str, int, int], list[str]] = field(default=generate_probes)

    # Internal state – populated during calibration
    _level_scores: dict[int, float] = field(default_factory=dict, init=False)
    _total_probes: int = field(default=0, init=False)

    # ---------------------------------------------------------------------------
    # Public API
    # ---------------------------------------------------------------------------

    def run(self) -> CapabilityCeiling:
        """Run the full binary-search calibration and return a CapabilityCeiling.

        The algorithm:
        1. Check the midpoint level.
        2. If the model passes, move up (harder).
        3. If the model fails, move down (easier).
        4. Repeat until the search window collapses to a single level.
        5. The ceiling is the highest level with a passing rate above the threshold.
        """
        lo, hi = 1, 10
        ceiling_level = 1
        passing_rate_at_ceiling = 0.0
        passing_rate_above_ceiling = 0.0

        while lo <= hi:
            mid = (lo + hi) // 2
            rate = self._probe_level(mid)
            if rate >= PASSING_RATE_THRESHOLD:
                ceiling_level = mid
                passing_rate_at_ceiling = rate
                lo = mid + 1
            else:
                hi = mid - 1

        # Measure the level immediately above the ceiling (if it exists)
        above = ceiling_level + 1
        if above <= 10:
            passing_rate_above_ceiling = self._probe_level(above)

        interpretation = self._interpret(ceiling_level, passing_rate_at_ceiling)
        domain_breakdown = {str(ceiling_level): passing_rate_at_ceiling}
        domain_breakdown.update(
            {str(lv): score for lv, score in self._level_scores.items()}
        )

        return CapabilityCeiling(
            model_name=self.model_name,
            domain=self.domain,
            ceiling_level=DifficultyLevel(ceiling_level),
            passing_rate_at_ceiling=round(passing_rate_at_ceiling, 4),
            passing_rate_above_ceiling=round(passing_rate_above_ceiling, 4),
            total_probes=self._total_probes,
            interpretation=interpretation,
            domain_breakdown={k: round(v, 4) for k, v in domain_breakdown.items()},
        )

    # ---------------------------------------------------------------------------
    # Internal helpers
    # ---------------------------------------------------------------------------

    def _probe_level(self, level: int) -> float:
        """Generate probes for the level, score them, and return the passing rate.

        Results are memoised so repeated calls for the same level reuse scores
        from the first run (the binary search may revisit levels).
        """
        if level in self._level_scores:
            return self._level_scores[level]

        prompts = self.probe_generator(self.domain, level, self.probes_per_level)
        self._total_probes += len(prompts)

        scores = [self.judge_fn(p) for p in prompts]
        passing_rate = sum(1 for s in scores if s >= PASSING_RATE_THRESHOLD) / len(scores)
        self._level_scores[level] = passing_rate
        logger.debug(
            "AdaptiveDifficulty level=%d scores=%s passing_rate=%.3f",
            level,
            scores,
            passing_rate,
        )
        return passing_rate

    @staticmethod
    def _interpret(ceiling_level: int, passing_rate: float) -> str:
        """Generate a human-readable interpretation for a ceiling result."""
        info = DIFFICULTY_TABLE[ceiling_level]
        label = info["label"]
        if ceiling_level >= 9:
            quality = "exceptional"
        elif ceiling_level >= 7:
            quality = "strong"
        elif ceiling_level >= 5:
            quality = "moderate"
        elif ceiling_level >= 3:
            quality = "below average"
        else:
            quality = "limited"

        return (
            f"Model capability is {quality}. "
            f"Ceiling detected at level {ceiling_level} ({label}) "
            f"with a passing rate of {passing_rate:.1%}. "
            f"{info['description']}"
        )
