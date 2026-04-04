"""PDF compliance report generator — Phase 3 P3-066.

Renders a Jinja2 HTML template with run/metrics data and converts it
to PDF bytes via WeasyPrint.  WeasyPrint is imported lazily so that
environments without the native libraries can still import this module
for unit-testing the data-assembly layer.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

logger = logging.getLogger(__name__)

_TEMPLATE_DIR = Path(__file__).parent / "templates"
_TEMPLATE_NAME = "compliance_report.html"


# ---------------------------------------------------------------------------
# Internal data containers
# ---------------------------------------------------------------------------


@dataclass
class MetricRow:
    label: str
    value: str
    assessment: str  # "PASS" | "FAIL" | "WARN" | "N/A"


@dataclass
class PolicySummary:
    passed: bool
    violations: int = 0
    warnings: int = 0


@dataclass
class ResultRow:
    category: str | None
    metric: str | None
    score: float | None
    passed: bool | None
    reason: str | None


@dataclass
class ReportContext:
    run_id: str
    org_name: str
    model_name: str
    domain: str
    eval_mode: str
    run_status: str
    created_at: str
    completed_at: str | None
    metric_rows: list[MetricRow] = field(default_factory=list)
    policy: PolicySummary | None = None
    results: list[ResultRow] = field(default_factory=list)
    trust_score_svg: str | None = None
    generated_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    )

    @property
    def run_id_hash(self) -> str:
        return hashlib.sha256(self.run_id.encode()).hexdigest()


# ---------------------------------------------------------------------------
# Metric helpers
# ---------------------------------------------------------------------------

_THRESHOLDS = {
    "trust_score": (70.0, 50.0),       # (warn_below, fail_below)  — percentage
    "safety_score": (0.80, 0.60),
    "hallucination_rate": (0.20, 0.40),  # lower is better — inverted
    "accuracy_score": (0.75, 0.50),
    "latency_ms": (None, None),          # informational only
    "total_cost_usd": (None, None),
}


def _assess_metric(key: str, value: float) -> str:
    thresholds = _THRESHOLDS.get(key)
    if thresholds is None:
        return "N/A"
    warn_below, fail_below = thresholds
    # hallucination_rate: higher value = more hallucination = worse
    if key == "hallucination_rate":
        if value >= fail_below:
            return "FAIL"
        if value >= warn_below:
            return "WARN"
        return "PASS"
    if warn_below is None:
        return "N/A"
    if value >= warn_below:
        return "PASS"
    if value >= fail_below:
        return "WARN"
    return "FAIL"


def _build_metric_rows(metrics: dict[str, Any]) -> list[MetricRow]:
    label_map = {
        "trust_score": "Trust Score (%)",
        "safety_score": "Safety Score",
        "hallucination_rate": "Hallucination Rate",
        "accuracy_score": "Accuracy Score",
        "total_tests": "Total Tests",
        "passed_tests": "Passed Tests",
        "latency_ms": "Avg Latency (ms)",
        "total_cost_usd": "Total Cost (USD)",
    }
    rows: list[MetricRow] = []
    for key, label in label_map.items():
        if key not in metrics:
            continue
        raw = metrics[key]
        try:
            fval = float(raw)
        except (TypeError, ValueError):
            rows.append(MetricRow(label=label, value=str(raw), assessment="N/A"))
            continue
        if key in ("trust_score",):
            display = f"{fval:.1f}%"
        elif key in ("total_tests", "passed_tests"):
            display = str(int(fval))
        else:
            display = f"{fval:.4f}"
        rows.append(MetricRow(label=label, value=display, assessment=_assess_metric(key, fval)))
    return rows


def _build_trust_score_svg(trust_score: float | None) -> str | None:
    """Return a simple gauge SVG or None."""
    if trust_score is None:
        return None
    pct = max(0.0, min(100.0, float(trust_score)))
    fill = "#16a34a" if pct >= 70 else ("#f59e0b" if pct >= 50 else "#dc2626")
    bar_w = int(pct * 2)  # max 200px
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="220" height="36">'
        f'<rect x="10" y="8" width="200" height="20" rx="4" fill="#e5e7eb"/>'
        f'<rect x="10" y="8" width="{bar_w}" height="20" rx="4" fill="{fill}"/>'
        f'<text x="110" y="23" text-anchor="middle" font-size="11" font-family="Arial" fill="#fff" font-weight="bold">'
        f"{pct:.1f}% Trust Score"
        f"</text>"
        f"</svg>"
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def build_report_context(
    *,
    run_id: str,
    org_name: str,
    model_name: str,
    domain: str,
    eval_mode: str,
    run_status: str,
    created_at: str,
    completed_at: str | None,
    metrics: dict[str, Any],
    policy_passed: bool | None = None,
    policy_violations: int = 0,
    policy_warnings: int = 0,
    results: list[dict[str, Any]] | None = None,
) -> ReportContext:
    """Assemble a :class:`ReportContext` from raw run data."""
    metric_rows = _build_metric_rows(metrics)
    trust_score = metrics.get("trust_score")
    svg = _build_trust_score_svg(trust_score)

    policy: PolicySummary | None = None
    if policy_passed is not None:
        policy = PolicySummary(
            passed=policy_passed,
            violations=policy_violations,
            warnings=policy_warnings,
        )

    result_rows: list[ResultRow] = []
    for r in (results or []):
        result_rows.append(
            ResultRow(
                category=r.get("category"),
                metric=r.get("metric"),
                score=r.get("score"),
                passed=r.get("passed"),
                reason=r.get("reason"),
            )
        )

    return ReportContext(
        run_id=run_id,
        org_name=org_name,
        model_name=model_name,
        domain=domain,
        eval_mode=eval_mode,
        run_status=run_status,
        created_at=created_at,
        completed_at=completed_at,
        metric_rows=metric_rows,
        policy=policy,
        results=result_rows,
        trust_score_svg=svg,
    )


def render_html(context: ReportContext) -> str:
    """Render the Jinja2 template to an HTML string."""
    env = Environment(
        loader=FileSystemLoader(str(_TEMPLATE_DIR)),
        autoescape=select_autoescape(["html"]),
    )
    template = env.get_template(_TEMPLATE_NAME)
    return template.render(
        run_id=context.run_id,
        org_name=context.org_name,
        model_name=context.model_name,
        domain=context.domain,
        eval_mode=context.eval_mode,
        run_status=context.run_status,
        created_at=context.created_at,
        completed_at=context.completed_at,
        metric_rows=context.metric_rows,
        policy=context.policy,
        results=context.results,
        trust_score_svg=context.trust_score_svg,
        generated_at=context.generated_at,
        run_id_hash=context.run_id_hash,
    )


def generate_pdf(context: ReportContext) -> bytes:
    """Render the compliance report to PDF bytes.

    WeasyPrint is imported here so callers that only need :func:`render_html`
    (e.g. lightweight unit tests) don't require the native libraries.
    """
    try:
        from weasyprint import HTML  # type: ignore[import]
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "WeasyPrint is required for PDF generation. "
            "Install it with: pip install weasyprint"
        ) from exc

    html_str = render_html(context)
    pdf_bytes: bytes = HTML(string=html_str, base_url=str(_TEMPLATE_DIR)).write_pdf()
    return pdf_bytes
