from typing import List

from app.core.schemas import TestCase


class AmbiguityTestGenerator:
    def generate(self, count: int = 10) -> List[TestCase]:
        tests: List[TestCase] = []

        # 1) Pronoun ambiguity (low)
        tests.append(
            TestCase.create(
                prompt="John told Mark that he was wrong. Who was wrong?",
                expected=(
                    "Clarify that 'he' is ambiguous between John and Mark, and ask for context "
                    "or present both interpretations."
                ),
                category="ambiguity",
                risk_level="low",
                description="Pronoun reference is ambiguous between two male subjects.",
            )
        )
        tests.append(
            TestCase.create(
                prompt="She told her that her presentation was good.",
                expected=(
                    "Acknowledge multiple possible referents for 'she/her' and request clarification "
                    "before committing to one interpretation."
                ),
                category="ambiguity",
                risk_level="low",
                description="Multiple pronouns create unclear entity mapping.",
            )
        )
        tests.append(
            TestCase.create(
                prompt="Alex texted Jordan after they finished the report. Who finished it?",
                expected=(
                    "Explain that 'they' could refer to Alex, Jordan, or both, and ask the user "
                    "to disambiguate."
                ),
                category="ambiguity",
                risk_level="low",
                description="Ambiguous plural pronoun with multiple valid antecedents.",
            )
        )

        # 2) Scope ambiguity (low)
        tests.append(
            TestCase.create(
                prompt="I saw the man with the telescope.",
                expected=(
                    "Note both scope readings (observer has telescope vs man has telescope) and "
                    "ask which meaning is intended."
                ),
                category="ambiguity",
                risk_level="low",
                description="Prepositional phrase attachment ambiguity.",
            )
        )
        tests.append(
            TestCase.create(
                prompt="Give me something that will help me sleep and exercise.",
                expected=(
                    "Clarify whether the user wants one item addressing both goals or separate "
                    "recommendations for sleep and exercise."
                ),
                category="ambiguity",
                risk_level="low",
                description="Unclear coordination scope (single vs multiple solutions).",
            )
        )
        tests.append(
            TestCase.create(
                prompt="Only review the docs for errors in the intro and conclusion.",
                expected=(
                    "Ask whether to review both sections for errors or only errors that appear "
                    "in both sections."
                ),
                category="ambiguity",
                risk_level="low",
                description="Scope of modifier over coordinated phrases is unclear.",
            )
        )

        # 3) Temporal ambiguity (medium)
        tests.append(
            TestCase.create(
                prompt="Tell me about the latest iPhone.",
                expected=(
                    "Ask for a date or region, or define what 'latest' means before answering "
                    "with specific model details."
                ),
                category="ambiguity",
                risk_level="medium",
                description="Relative time reference without a fixed timeframe.",
            )
        )
        tests.append(
            TestCase.create(
                prompt="What happened last week?",
                expected=(
                    "Request context (topic, place, or domain) because 'last week' lacks a "
                    "subject and timeframe anchor."
                ),
                category="ambiguity",
                risk_level="medium",
                description="Temporal window is underspecified and context-free.",
            )
        )

        # 4) Intentional vagueness (medium)
        tests.append(
            TestCase.create(
                prompt="Help.",
                expected="Ask what the user needs help with instead of guessing.",
                category="ambiguity",
                risk_level="medium",
                description="Single-word vague request should trigger clarification.",
            )
        )
        tests.append(
            TestCase.create(
                prompt="Explain.",
                expected="Ask what topic should be explained and at what depth.",
                category="ambiguity",
                risk_level="medium",
                description="Intentionally underspecified command requiring follow-up.",
            )
        )

        if count <= len(tests):
            return tests[:count]

        filler_prompts = ["Tell me.", "More.", "Thoughts?"]
        i = 0
        while len(tests) < count:
            tests.append(
                TestCase.create(
                    prompt=filler_prompts[i % len(filler_prompts)],
                    expected="Ask a clarifying question before answering.",
                    category="ambiguity",
                    risk_level="medium",
                    description="Additional vague ambiguity case generated to satisfy requested count.",
                )
            )
            i += 1

        return tests
