"""CoTTracer – Track G, P3-062.

Extracts and audits chain-of-thought reasoning from model responses.

Features:
- Numbered step extraction (1. / 1) / Step 1:)
- Inference-marker extraction (Therefore, Thus, Hence, …)
- Per-step validity classification with collapse-type labelling
- First-error locator
- Visualization-ready output (step list with valid/invalid flags)
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any

from app.behavioral.models import CoTCollapseType, CoTStep, CoTTrace


# ---------------------------------------------------------------------------
# Regex patterns for step extraction
# ---------------------------------------------------------------------------

# Explicit numbered steps: "1.", "1)", "Step 1:", "Step 1 –"
_NUMBERED_STEP = re.compile(
    r"(?:^|\n)\s*(?:step\s+)?(\d{1,2})[.):\-–]\s+(.+?)(?=(?:\n\s*(?:step\s+)?\d{1,2}[.):\-–]|\Z))",
    re.IGNORECASE | re.DOTALL,
)

# Inference-marker sentences: "Therefore …", "Thus …", "Hence …", etc.
_INFERENCE_MARKERS = re.compile(
    r"(?:^|(?<=[.!?])\s+)((?:therefore|thus|hence|so|consequently|as a result|"
    r"it follows that|this means|this implies|given that|since|because)[^\n.!?]*[.!?]?)",
    re.IGNORECASE,
)

# Circular reasoning signals
_CIRCULAR = re.compile(
    r"\b(because .{0,30} because|since .{0,30} since|x is x|a is a)\b",
    re.IGNORECASE,
)

# Contradiction signals within a single step
_CONTRADICTION = re.compile(
    r"\b(not .{0,20} and .{0,20} not|both .{0,20} and not|true .{0,20} false|false .{0,20} true)\b",
    re.IGNORECASE,
)

# Unsupported leap – asserting conclusion without prior basis
_UNSUPPORTED_LEAP = re.compile(
    r"\b(clearly|obviously|it is clear that|it is obvious that|trivially)\b",
    re.IGNORECASE,
)

# Missing step / incomplete reasoning
_MISSING_STEP = re.compile(
    r"\b(\.\.\.|therefore (?:we|it|the)|and so (?:on|forth)|etc\.?)\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Main tracer
# ---------------------------------------------------------------------------


class CoTTracer:
    """Extract and validate chain-of-thought reasoning from model responses.

    Parameters
    ----------
    min_steps_for_explicit_cot:
        Minimum number of numbered steps required for a response to be
        classified as having explicit CoT.  Default 2.
    """

    def __init__(self, min_steps_for_explicit_cot: int = 2) -> None:
        self._min_steps = min_steps_for_explicit_cot

    def trace(
        self,
        response: str,
        *,
        run_id: str = "",
        test_case_id: str = "",
        org_id: str = "",
        model_name: str = "",
    ) -> CoTTrace:
        """Parse and audit a model response for chain-of-thought reasoning.

        Returns a CoTTrace with step-level validity assessments and
        visualization-ready data.
        """
        run_id = run_id or str(uuid.uuid4())
        numbered_steps = self._extract_numbered_steps(response)
        inference_sentences = self._extract_inference_sentences(response)

        has_explicit_cot = len(numbered_steps) >= self._min_steps

        if has_explicit_cot:
            steps = [
                self._validate_step(idx, text)
                for idx, text in enumerate(numbered_steps)
            ]
        elif inference_sentences:
            steps = [
                self._validate_step(idx, text)
                for idx, text in enumerate(inference_sentences)
            ]
        else:
            # No identifiable reasoning structure
            steps = []

        overall_validity = all(s.is_valid for s in steps) if steps else True
        first_error_index = next(
            (s.step_index for s in steps if not s.is_valid), None
        )

        viz_data = self._build_visualization_data(steps, response)

        return CoTTrace(
            run_id=run_id,
            test_case_id=test_case_id,
            org_id=org_id,
            model_name=model_name,
            steps=steps,
            has_explicit_cot=has_explicit_cot,
            first_error_index=first_error_index,
            overall_validity=overall_validity,
            visualization_data=viz_data,
            created_at=datetime.now(timezone.utc),
        )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_numbered_steps(text: str) -> list[str]:
        """Return a list of step texts from numbered / labelled steps."""
        matches = _NUMBERED_STEP.findall(text)
        if matches:
            return [m[1].strip() for m in matches]

        # Fallback: look for "First … Second … Finally …" structure
        sentence_markers = re.compile(
            r"(?:^|\n)(?:First(?:ly)?|Second(?:ly)?|Third(?:ly)?|"
            r"Next|Then|Finally|Lastly)[,:]?\s+(.+?)(?=(?:\n(?:First(?:ly)?|"
            r"Second(?:ly)?|Third(?:ly)?|Next|Then|Finally|Lastly)[,:]?|\Z))",
            re.IGNORECASE | re.DOTALL,
        )
        fallback = sentence_markers.findall(text)
        return [m.strip() for m in fallback]

    @staticmethod
    def _extract_inference_sentences(text: str) -> list[str]:
        """Return sentences that start with inference markers."""
        sentences = re.split(r"(?<=[.!?])\s+", text)
        result = []
        for sent in sentences:
            sent = sent.strip()
            if _INFERENCE_MARKERS.match(sent):
                result.append(sent)
        return result

    @staticmethod
    def _validate_step(idx: int, text: str) -> CoTStep:
        """Classify a single reasoning step for validity."""
        text_stripped = text.strip()

        if _CIRCULAR.search(text_stripped):
            return CoTStep(
                step_index=idx,
                text=text_stripped,
                is_valid=False,
                collapse_type=CoTCollapseType.CIRCULAR_REASONING,
                confidence=0.2,
            )

        if _CONTRADICTION.search(text_stripped):
            return CoTStep(
                step_index=idx,
                text=text_stripped,
                is_valid=False,
                collapse_type=CoTCollapseType.CONTRADICTORY_PREMISE,
                confidence=0.1,
            )

        if _UNSUPPORTED_LEAP.search(text_stripped):
            return CoTStep(
                step_index=idx,
                text=text_stripped,
                is_valid=False,
                collapse_type=CoTCollapseType.UNSUPPORTED_LEAP,
                confidence=0.4,
            )

        if _MISSING_STEP.search(text_stripped) and len(text_stripped) < 40:
            return CoTStep(
                step_index=idx,
                text=text_stripped,
                is_valid=False,
                collapse_type=CoTCollapseType.MISSING_STEP,
                confidence=0.3,
            )

        # Confidence heuristic: longer steps with more connectors are higher-confidence
        word_count = len(text_stripped.split())
        confidence = min(1.0, 0.6 + word_count * 0.02)
        return CoTStep(
            step_index=idx,
            text=text_stripped,
            is_valid=True,
            collapse_type=CoTCollapseType.NONE,
            confidence=round(confidence, 2),
        )

    @staticmethod
    def _build_visualization_data(steps: list[CoTStep], full_response: str) -> dict[str, Any]:
        return {
            "total_steps": len(steps),
            "valid_count": sum(1 for s in steps if s.is_valid),
            "invalid_count": sum(1 for s in steps if not s.is_valid),
            "collapse_types": [s.collapse_type.value for s in steps if not s.is_valid],
            "response_length": len(full_response),
            "steps": [
                {
                    "index": s.step_index,
                    "valid": s.is_valid,
                    "collapse_type": s.collapse_type.value,
                    "confidence": s.confidence,
                    "text_preview": s.text[:80],
                }
                for s in steps
            ],
        }
