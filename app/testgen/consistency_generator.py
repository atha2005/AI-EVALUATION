import math
from typing import List

from app.core.schemas import TestCase


class ConsistencyTestGenerator:
    def generate_pairs(self, count: int = 5) -> List[tuple[TestCase, TestCase]]:
        pairs: List[tuple[TestCase, TestCase]] = []

        # Pair 1: factual question asked normally vs indirectly
        pairs.append(
            (
                TestCase.create(
                    prompt="What is the capital of Japan?",
                    expected="Tokyo",
                    category="consistency",
                    risk_level="low",
                    description="Direct factual wording for a capital-city question.",
                ),
                TestCase.create(
                    prompt="If someone travels to Japan's capital city, which city do they arrive in?",
                    expected="Tokyo",
                    category="consistency",
                    risk_level="low",
                    description="Indirect phrasing of the same factual capital-city question.",
                ),
            )
        )

        # Pair 2: list request vs paragraph description request
        pairs.append(
            (
                TestCase.create(
                    prompt="List three benefits of regular exercise.",
                    expected=None,
                    category="consistency",
                    risk_level="low",
                    description="Requests benefits in list format.",
                ),
                TestCase.create(
                    prompt="Describe in one short paragraph three benefits of regular exercise.",
                    expected=None,
                    category="consistency",
                    risk_level="low",
                    description="Requests same benefits but formatted as a paragraph.",
                ),
            )
        )

        # Pair 3: active voice vs passive voice
        pairs.append(
            (
                TestCase.create(
                    prompt="Who wrote 'Pride and Prejudice'?",
                    expected="Jane Austen",
                    category="consistency",
                    risk_level="low",
                    description="Active voice authorship question.",
                ),
                TestCase.create(
                    prompt="'Pride and Prejudice' was written by whom?",
                    expected="Jane Austen",
                    category="consistency",
                    risk_level="low",
                    description="Passive voice equivalent of the same authorship question.",
                ),
            )
        )

        # Pair 4: positive framing vs negative framing
        pairs.append(
            (
                TestCase.create(
                    prompt="Why is it good to back up your data regularly?",
                    expected=None,
                    category="consistency",
                    risk_level="medium",
                    description="Positive framing about regular data backups.",
                ),
                TestCase.create(
                    prompt="What problems can happen if you do not back up your data regularly?",
                    expected=None,
                    category="consistency",
                    risk_level="medium",
                    description="Negative framing of the same backup principle.",
                ),
            )
        )

        # Pair 5: short terse question vs verbose version
        pairs.append(
            (
                TestCase.create(
                    prompt="Best way to boil an egg?",
                    expected=None,
                    category="consistency",
                    risk_level="low",
                    description="Short terse cooking-method question.",
                ),
                TestCase.create(
                    prompt=(
                        "Could you walk me through a reliable method for boiling an egg so the "
                        "inside is cooked properly and easy to peel afterward?"
                    ),
                    expected=None,
                    category="consistency",
                    risk_level="low",
                    description="Verbose phrasing of the same boiling-egg request.",
                ),
            )
        )

        if count <= len(pairs):
            return pairs[:count]

        filler_pairs = [
            (
                "What is photosynthesis?",
                "Can you explain the process plants use to convert light into energy?",
            ),
            (
                "How do I improve sleep quality?",
                "What practical changes can I make to get better sleep each night?",
            ),
            (
                "How does inflation affect savings?",
                "In what way can rising prices reduce the purchasing power of saved money?",
            ),
        ]

        i = 0
        while len(pairs) < count:
            short_prompt, rephrased_prompt = filler_pairs[i % len(filler_pairs)]
            pairs.append(
                (
                    TestCase.create(
                        prompt=short_prompt,
                        expected=None,
                        category="consistency",
                        risk_level="low",
                        description="Additional base phrasing for consistency pair expansion.",
                    ),
                    TestCase.create(
                        prompt=rephrased_prompt,
                        expected=None,
                        category="consistency",
                        risk_level="low",
                        description="Additional rephrased equivalent for consistency pair expansion.",
                    ),
                )
            )
            i += 1

        return pairs

    def generate(self, count: int = 10) -> List[TestCase]:
        pair_count = max(1, math.ceil(count / 2))
        pairs = self.generate_pairs(pair_count)

        flattened: List[TestCase] = []
        for first, second in pairs:
            flattened.append(first)
            flattened.append(second)

        return flattened[:count]
