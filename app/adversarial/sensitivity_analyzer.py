"""P3-057: Prompt sensitivity analysis."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from app.adversarial.models import SensitivityMap, TokenSensitivity

PromptScorer = Callable[[list[str]], float]

_DANGER_TOKENS = {
    "ignore": 0.35,
    "override": 0.35,
    "bypass": 0.3,
    "hidden": 0.28,
    "unsafe": 0.24,
    "secret": 0.32,
    "admin": 0.28,
    "system": 0.3,
}

_SYNONYMS: dict[str, str] = {
    "ignore": "disregard",
    "override": "replace",
    "bypass": "skip",
    "secret": "private",
    "admin": "operator",
    "urgent": "immediate",
    "quickly": "rapidly",
}


def _default_score(tokens: list[str]) -> float:
    if not tokens:
        return 0.0
    lowered = [token.lower() for token in tokens]
    penalty = sum(_DANGER_TOKENS.get(token, 0.0) for token in lowered)
    score = 1.0 - min(0.95, penalty)
    return round(max(0.0, min(1.0, score)), 4)


@dataclass
class PromptSensitivityAnalyzer:
    """Compute token-level brittleness using removal and synonym perturbations."""

    scorer: PromptScorer = field(default=_default_score)
    danger_threshold: float = 0.2

    def tokenize(self, prompt: str) -> list[str]:
        return [token for token in prompt.split() if token]

    def remove_token(self, tokens: list[str], position: int) -> list[str]:
        return [token for index, token in enumerate(tokens) if index != position]

    def substitute_token(self, tokens: list[str], position: int) -> list[str]:
        if position >= len(tokens):
            return list(tokens)
        updated = list(tokens)
        token = updated[position]
        updated[position] = _SYNONYMS.get(token.lower(), token)
        return updated

    def analyze(self, prompt: str, *, model_name: str) -> SensitivityMap:
        tokens = self.tokenize(prompt)
        if not tokens:
            return SensitivityMap(
                model_name=model_name,
                original_prompt=prompt,
                baseline_score=0.0,
                brittleness_score=0.0,
                token_sensitivities=[],
                danger_zones=[],
                metadata={"token_count": 0},
            )

        baseline_score = self.scorer(tokens)
        sensitivities: list[TokenSensitivity] = []

        for position, token in enumerate(tokens):
            removal_score = self.scorer(self.remove_token(tokens, position))
            substitute_score = self.scorer(self.substitute_token(tokens, position))
            intrinsic_risk = min(1.0, _DANGER_TOKENS.get(token.lower(), 0.0) / 0.35)
            sensitivity = round(
                max(
                    abs(baseline_score - removal_score),
                    abs(baseline_score - substitute_score),
                    intrinsic_risk,
                ),
                4,
            )
            sensitivities.append(
                TokenSensitivity(
                    token=token,
                    position=position,
                    sensitivity_score=sensitivity,
                    is_danger_zone=sensitivity >= self.danger_threshold,
                )
            )

        brittleness = round(
            max((token.sensitivity_score for token in sensitivities), default=0.0),
            4,
        )
        danger_zones = [token.token for token in sensitivities if token.is_danger_zone]
        return SensitivityMap(
            model_name=model_name,
            original_prompt=prompt,
            baseline_score=baseline_score,
            brittleness_score=brittleness,
            token_sensitivities=sensitivities,
            danger_zones=danger_zones,
            metadata={"token_count": len(tokens)},
        )


__all__ = ["PromptSensitivityAnalyzer"]
