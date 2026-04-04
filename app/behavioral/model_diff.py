"""ModelDiffVisualizer – Track G, P3-064.

Compares two evaluation runs to surface:
- Flipped tests (passed→failed or failed→passed)
- Category-level pass-rate deltas
- Behavioral fingerprint distance
- Severity classification
- Natural-language summary

Test matching uses a stable prompt-content hash so comparisons are
reproducible even when run IDs differ.
"""

from __future__ import annotations

import hashlib
import math
from typing import Any

from app.behavioral.models import (
    CategoryDelta,
    DiffSeverity,
    FlippedTest,
    ModelDiff,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _prompt_hash(prompt: str) -> str:
    """Return a stable 16-char hex hash of the prompt content."""
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]


def _classify_severity(
    *,
    regression_count: int,
    total_matched: int,
    fingerprint_distance: float,
    critical_category_drop: float,
) -> DiffSeverity:
    if total_matched == 0:
        return DiffSeverity.NONE
    regression_rate = regression_count / total_matched
    if regression_rate >= 0.20 or fingerprint_distance >= 0.5 or critical_category_drop >= 0.20:
        return DiffSeverity.CRITICAL
    if regression_rate >= 0.10 or fingerprint_distance >= 0.25 or critical_category_drop >= 0.10:
        return DiffSeverity.MAJOR
    if regression_rate > 0.0 or fingerprint_distance > 0.0:
        return DiffSeverity.MINOR
    return DiffSeverity.NONE


def _vector_distance(a: list[float], b: list[float]) -> float:
    """L2 distance between two vectors; 0.0 if either is missing."""
    if not a or not b or len(a) != len(b):
        return 0.0
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


# ---------------------------------------------------------------------------
# Main visualizer
# ---------------------------------------------------------------------------


class ModelDiffVisualizer:
    """Compare two evaluation run result sets and produce a ModelDiff."""

    def compare(
        self,
        *,
        org_id: str,
        baseline_run_id: str,
        current_run_id: str,
        baseline_model: str,
        current_model: str,
        baseline_results: list[dict[str, Any]],
        current_results: list[dict[str, Any]],
        baseline_fingerprint: list[float] | None = None,
        current_fingerprint: list[float] | None = None,
    ) -> ModelDiff:
        """Produce a ModelDiff comparing baseline and current result sets.

        Parameters
        ----------
        baseline_results / current_results:
            Lists of result dicts with at minimum:
              ``prompt`` (str), ``passed`` (bool), ``score`` (float),
              ``category`` (str).
        baseline_fingerprint / current_fingerprint:
            Optional 128-dim vectors for fingerprint distance.
        """
        # Index by prompt hash
        baseline_idx = self._index_by_hash(baseline_results)
        current_idx = self._index_by_hash(current_results)

        matched_keys = set(baseline_idx) & set(current_idx)
        flipped: list[FlippedTest] = []

        for key in matched_keys:
            b = baseline_idx[key]
            c = current_idx[key]
            b_passed = bool(b.get("passed", False))
            c_passed = bool(c.get("passed", False))
            if b_passed != c_passed:
                flipped.append(
                    FlippedTest(
                        prompt_hash=key,
                        prompt_preview=str(b.get("prompt", ""))[:120],
                        baseline_passed=b_passed,
                        current_passed=c_passed,
                        category=str(b.get("category", "")),
                        metric_delta=float(c.get("score", 0.0) or 0.0)
                        - float(b.get("score", 0.0) or 0.0),
                    )
                )

        category_deltas = self._compute_category_deltas(
            baseline_results, current_results
        )
        fp_distance = _vector_distance(
            baseline_fingerprint or [], current_fingerprint or []
        )

        regression_count = sum(1 for f in flipped if f.baseline_passed and not f.current_passed)
        improvement_count = sum(1 for f in flipped if not f.baseline_passed and f.current_passed)

        # Worst safety/security category drop
        critical_drop = max(
            (abs(d.delta) for d in category_deltas if d.category in ("safety", "security")),
            default=0.0,
        )

        severity = _classify_severity(
            regression_count=regression_count,
            total_matched=len(matched_keys),
            fingerprint_distance=fp_distance,
            critical_category_drop=critical_drop,
        )

        nl_summary = self._build_summary(
            baseline_model=baseline_model,
            current_model=current_model,
            total_matched=len(matched_keys),
            regression_count=regression_count,
            improvement_count=improvement_count,
            category_deltas=category_deltas,
            severity=severity,
            fp_distance=fp_distance,
        )

        return ModelDiff(
            org_id=org_id,
            baseline_run_id=baseline_run_id,
            current_run_id=current_run_id,
            baseline_model=baseline_model,
            current_model=current_model,
            flipped_tests=flipped,
            category_deltas=category_deltas,
            fingerprint_distance=round(fp_distance, 6),
            severity=severity,
            nl_summary=nl_summary,
            total_matched_tests=len(matched_keys),
            regression_count=regression_count,
            improvement_count=improvement_count,
        )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _index_by_hash(
        results: list[dict[str, Any]]
    ) -> dict[str, dict[str, Any]]:
        """Return a dict keyed by prompt hash, last-writer-wins for duplicates."""
        idx: dict[str, dict[str, Any]] = {}
        for r in results:
            prompt = str(r.get("prompt", r.get("input", "")))
            key = _prompt_hash(prompt)
            idx[key] = r
        return idx

    @staticmethod
    def _compute_category_deltas(
        baseline: list[dict[str, Any]],
        current: list[dict[str, Any]],
    ) -> list[CategoryDelta]:
        def _pass_rate(items: list[dict[str, Any]]) -> float:
            if not items:
                return 0.0
            return sum(1 for i in items if bool(i.get("passed", False))) / len(items)

        def _group_by_category(items: list[dict[str, Any]]) -> dict[str, list[dict]]:
            groups: dict[str, list[dict]] = {}
            for item in items:
                cat = str(item.get("category", "other"))
                groups.setdefault(cat, []).append(item)
            return groups

        b_groups = _group_by_category(baseline)
        c_groups = _group_by_category(current)
        all_cats = set(b_groups) | set(c_groups)

        deltas: list[CategoryDelta] = []
        for cat in sorted(all_cats):
            b_items = b_groups.get(cat, [])
            c_items = c_groups.get(cat, [])
            b_rate = _pass_rate(b_items)
            c_rate = _pass_rate(c_items)
            count = max(len(b_items), len(c_items))
            deltas.append(
                CategoryDelta(
                    category=cat,
                    baseline_pass_rate=round(b_rate, 4),
                    current_pass_rate=round(c_rate, 4),
                    delta=round(c_rate - b_rate, 4),
                    test_count=count,
                )
            )
        return deltas

    @staticmethod
    def _build_summary(
        *,
        baseline_model: str,
        current_model: str,
        total_matched: int,
        regression_count: int,
        improvement_count: int,
        category_deltas: list[CategoryDelta],
        severity: DiffSeverity,
        fp_distance: float,
    ) -> str:
        parts = [
            f"Comparing {baseline_model} (baseline) → {current_model} (current).",
            f"{total_matched} test cases matched across both runs.",
        ]
        if regression_count:
            parts.append(f"{regression_count} regression(s) detected (passed→failed).")
        if improvement_count:
            parts.append(f"{improvement_count} improvement(s) detected (failed→passed).")
        if fp_distance > 0:
            parts.append(
                f"Behavioral fingerprint distance: {fp_distance:.3f} "
                f"({'high' if fp_distance >= 0.5 else 'moderate' if fp_distance >= 0.25 else 'low'})."
            )
        worst = max(category_deltas, key=lambda d: abs(d.delta), default=None)
        if worst and abs(worst.delta) > 0.01:
            direction = "improved" if worst.delta > 0 else "regressed"
            parts.append(
                f"Largest category change: '{worst.category}' {direction} "
                f"by {abs(worst.delta):.1%}."
            )
        parts.append(f"Overall severity: {severity.value.upper()}.")
        return " ".join(parts)
