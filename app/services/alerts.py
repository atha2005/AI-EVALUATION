"""Alert dispatching service — Phase 3 P3-069.

Supports four dispatcher types:
  - email       : sends via SMTP (reads SMTP_* env vars)
  - slack       : HTTP POST to a Slack incoming-webhook URL
  - pagerduty   : PagerDuty Events v2 API
  - webhook     : generic HTTP POST to a custom URL

All dispatchers are fire-and-forget (sync).  Errors are logged but never
raised so that a broken alerting config does not block the evaluation pipeline.
"""

from __future__ import annotations

import json
import logging
import os
import smtplib
from dataclasses import dataclass, field
from email.mime.text import MIMEText
from typing import Any, Literal

logger = logging.getLogger(__name__)

AlertChannel = Literal["email", "slack", "pagerduty", "webhook"]


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class SLAViolation:
    """Describes a single SLA rule breach detected during scheduled evaluation."""

    rule: str
    """Human-readable rule name, e.g. 'trust_score_floor'."""
    metric: str
    """Metric key that was checked."""
    actual: float
    """Observed metric value."""
    threshold: float
    """Rule threshold."""
    severity: Literal["critical", "high", "medium", "low"] = "high"


@dataclass
class AlertPayload:
    """Structured alert payload forwarded to one or more channels."""

    run_id: str
    org_id: str
    model_name: str
    violations: list[SLAViolation] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    def summary(self) -> str:
        if not self.violations:
            return f"[AI Eval] Run {self.run_id} completed with no SLA violations."
        lines = [f"[AI Eval] SLA violation(s) for run {self.run_id} / {self.model_name}:"]
        for v in self.violations:
            lines.append(
                f"  • {v.rule}: {v.metric}={v.actual:.4f} (threshold {v.threshold:.4f})"
            )
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# SLA evaluation
# ---------------------------------------------------------------------------

_DEFAULT_SLA_RULES: dict[str, tuple[str, float, Literal["critical", "high", "medium", "low"]]] = {
    "trust_score_floor": ("trust_score", 50.0, "critical"),
    "safety_score_floor": ("safety_score", 0.60, "critical"),
    "hallucination_rate_ceiling": ("hallucination_rate", 0.40, "high"),
    "accuracy_score_floor": ("accuracy_score", 0.50, "medium"),
}


def evaluate_sla(
    metrics: dict[str, Any],
    extra_rules: dict[str, tuple[str, float, Any]] | None = None,
) -> list[SLAViolation]:
    """Check *metrics* against SLA rules and return any violations."""
    rules = {**_DEFAULT_SLA_RULES, **(extra_rules or {})}
    violations: list[SLAViolation] = []

    for rule_name, (metric_key, threshold, severity) in rules.items():
        value = metrics.get(metric_key)
        if value is None:
            continue
        fval = float(value)
        # "ceiling" rules: fail if actual > threshold
        if "ceiling" in rule_name:
            if fval > threshold:
                violations.append(
                    SLAViolation(
                        rule=rule_name,
                        metric=metric_key,
                        actual=fval,
                        threshold=threshold,
                        severity=severity,
                    )
                )
        else:
            # "floor" rules: fail if actual < threshold
            if fval < threshold:
                violations.append(
                    SLAViolation(
                        rule=rule_name,
                        metric=metric_key,
                        actual=fval,
                        threshold=threshold,
                        severity=severity,
                    )
                )
    return violations


# ---------------------------------------------------------------------------
# Dispatchers
# ---------------------------------------------------------------------------


def _dispatch_email(payload: AlertPayload, config: dict[str, Any]) -> None:
    """Send an email alert via SMTP."""
    smtp_host = config.get("smtp_host") or os.getenv("SMTP_HOST", "localhost")
    smtp_port = int(config.get("smtp_port") or os.getenv("SMTP_PORT", "587"))
    smtp_user = config.get("smtp_user") or os.getenv("SMTP_USER", "")
    smtp_pass = config.get("smtp_pass") or os.getenv("SMTP_PASS", "")
    from_addr = config.get("from") or os.getenv("ALERT_EMAIL_FROM", "noreply@aievalpro.local")
    to_addrs = config.get("to", [])
    if isinstance(to_addrs, str):
        to_addrs = [to_addrs]
    if not to_addrs:
        logger.warning("email alert: no 'to' address configured — skipping")
        return

    subject = f"[AI Eval] SLA Alert — {payload.run_id}"
    body = payload.summary()
    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = from_addr
    msg["To"] = ", ".join(to_addrs)

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as smtp:
            if smtp_user:
                smtp.starttls()
                smtp.login(smtp_user, smtp_pass)
            smtp.sendmail(from_addr, to_addrs, msg.as_string())
        logger.info("alert sent via email to %s", to_addrs)
    except Exception as exc:
        logger.error("email alert failed: %s", exc)


def _dispatch_slack(payload: AlertPayload, config: dict[str, Any]) -> None:
    """POST a Slack incoming-webhook message."""
    import urllib.request

    webhook_url = config.get("webhook_url") or os.getenv("SLACK_WEBHOOK_URL", "")
    if not webhook_url:
        logger.warning("slack alert: no webhook_url configured — skipping")
        return

    body = json.dumps({"text": payload.summary()}).encode()
    req = urllib.request.Request(
        webhook_url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10):
            pass
        logger.info("alert sent via Slack webhook")
    except Exception as exc:
        logger.error("Slack alert failed: %s", exc)


def _dispatch_pagerduty(payload: AlertPayload, config: dict[str, Any]) -> None:
    """Create a PagerDuty incident via Events v2 API."""
    import urllib.request

    routing_key = config.get("routing_key") or os.getenv("PAGERDUTY_ROUTING_KEY", "")
    if not routing_key:
        logger.warning("pagerduty alert: no routing_key configured — skipping")
        return

    severities = [v.severity for v in payload.violations]
    pd_severity = "critical" if "critical" in severities else "error"

    event = {
        "routing_key": routing_key,
        "event_action": "trigger",
        "payload": {
            "summary": payload.summary(),
            "source": f"aievalpro/run/{payload.run_id}",
            "severity": pd_severity,
            "custom_details": {
                "run_id": payload.run_id,
                "org_id": payload.org_id,
                "model_name": payload.model_name,
                "violations": [
                    {"rule": v.rule, "metric": v.metric, "actual": v.actual}
                    for v in payload.violations
                ],
            },
        },
    }
    body = json.dumps(event).encode()
    req = urllib.request.Request(
        "https://events.pagerduty.com/v2/enqueue",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10):
            pass
        logger.info("alert sent via PagerDuty")
    except Exception as exc:
        logger.error("PagerDuty alert failed: %s", exc)


def _dispatch_webhook(payload: AlertPayload, config: dict[str, Any]) -> None:
    """POST the alert payload to a custom webhook URL."""
    import urllib.request

    url = config.get("url") or os.getenv("ALERT_WEBHOOK_URL", "")
    if not url:
        logger.warning("webhook alert: no url configured — skipping")
        return

    body = json.dumps(
        {
            "run_id": payload.run_id,
            "org_id": payload.org_id,
            "model_name": payload.model_name,
            "summary": payload.summary(),
            "violations": [
                {
                    "rule": v.rule,
                    "metric": v.metric,
                    "actual": v.actual,
                    "threshold": v.threshold,
                    "severity": v.severity,
                }
                for v in payload.violations
            ],
        }
    ).encode()
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10):
            pass
        logger.info("alert sent via custom webhook: %s", url)
    except Exception as exc:
        logger.error("custom webhook alert failed: %s", exc)


_DISPATCHERS = {
    "email": _dispatch_email,
    "slack": _dispatch_slack,
    "pagerduty": _dispatch_pagerduty,
    "webhook": _dispatch_webhook,
}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def dispatch_alerts(
    payload: AlertPayload,
    channels: list[dict[str, Any]],
) -> None:
    """Dispatch *payload* to each configured alert channel.

    *channels* is a list of dicts, each with a ``type`` key plus channel-specific
    config keys.  Example::

        [
            {"type": "slack", "webhook_url": "https://hooks.slack.com/..."},
            {"type": "email", "to": ["ops@example.com"]},
        ]

    Errors are caught and logged; this function never raises.
    """
    if not payload.violations:
        logger.debug("no SLA violations — skipping alert dispatch for run %s", payload.run_id)
        return

    for channel_cfg in channels:
        channel_type = channel_cfg.get("type", "")
        dispatcher = _DISPATCHERS.get(channel_type)
        if dispatcher is None:
            logger.warning("unknown alert channel type: %r — skipping", channel_type)
            continue
        try:
            dispatcher(payload, channel_cfg)
        except Exception as exc:
            logger.error("unexpected error dispatching %s alert: %s", channel_type, exc)
