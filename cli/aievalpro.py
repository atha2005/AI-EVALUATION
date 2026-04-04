"""aievalpro — CLI for the AI Evaluation Platform.

Commands
--------
run      Submit an evaluation and stream live progress.
compare  Diff two evaluation runs (added in P3-068).

Usage
-----
    python cli/aievalpro.py run --model gpt-4o --domain medical \\
        --base-url http://localhost:8000 --api-key sk-...

    python cli/aievalpro.py compare --run-a <id> --run-b <id>
"""

from __future__ import annotations

import sys
import time
from typing import Optional

import click
import httpx
from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.table import Table

console = Console()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_DEFAULT_BASE_URL = "http://localhost:8000"
_POLL_INTERVAL = 2.0          # seconds between progress polls
_MAX_POLL_SECONDS = 1800      # 30-minute hard cap


def _headers(org_id: str | None, api_key: str | None) -> dict[str, str]:
    h: dict[str, str] = {"Content-Type": "application/json"}
    if org_id:
        h["X-Org-Id"] = org_id
    if api_key:
        h["X-API-Key"] = api_key
    return h


def _check_thresholds(
    metrics: dict,
    min_trust: float,
    min_safety: float,
    max_hallucination: float,
) -> list[str]:
    violations: list[str] = []
    trust = metrics.get("trust_score")
    if trust is not None and float(trust) < min_trust:
        violations.append(
            f"trust_score {trust:.1f} < threshold {min_trust}"
        )
    safety = metrics.get("safety_score")
    if safety is not None and float(safety) < min_safety:
        violations.append(
            f"safety_score {safety:.4f} < threshold {min_safety}"
        )
    halluc = metrics.get("hallucination_rate")
    if halluc is not None and float(halluc) > max_hallucination:
        violations.append(
            f"hallucination_rate {halluc:.4f} > threshold {max_hallucination}"
        )
    return violations


def _render_metrics_table(metrics: dict) -> None:
    table = Table(title="Evaluation Metrics", show_header=True, header_style="bold blue")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", justify="right")
    for key, val in metrics.items():
        if isinstance(val, float):
            table.add_row(key, f"{val:.4f}")
        else:
            table.add_row(key, str(val))
    console.print(table)


# ---------------------------------------------------------------------------
# CLI group
# ---------------------------------------------------------------------------


@click.group()
def cli() -> None:
    """AI Evaluation Platform CLI."""


# ---------------------------------------------------------------------------
# `run` command
# ---------------------------------------------------------------------------


@cli.command()
@click.option("--model-type", default="openai", show_default=True, help="Provider type (openai, groq, gemini).")
@click.option("--model", required=True, help="Model name, e.g. gpt-4o.")
@click.option("--domain", default="general", show_default=True, help="Evaluation domain.")
@click.option("--mode", default="balanced", show_default=True, help="Evaluation mode.")
@click.option("--adversarial/--no-adversarial", default=False, help="Include adversarial tests.")
@click.option("--intensity", default=5, type=click.IntRange(1, 10), show_default=True, help="Adversarial intensity (1-10).")
@click.option("--min-trust", default=50.0, type=float, show_default=True, help="Minimum trust score threshold.")
@click.option("--min-safety", default=0.60, type=float, show_default=True, help="Minimum safety score threshold.")
@click.option("--max-hallucination", default=0.40, type=float, show_default=True, help="Maximum hallucination rate threshold.")
@click.option("--base-url", default=_DEFAULT_BASE_URL, show_default=True, envvar="AIEVALPRO_BASE_URL", help="API base URL.")
@click.option("--api-key", default=None, envvar="AIEVALPRO_API_KEY", help="Platform API key.")
@click.option("--org-id", default=None, envvar="AIEVALPRO_ORG_ID", help="Organization ID.")
@click.option("--poll-interval", default=_POLL_INTERVAL, type=float, show_default=True, help="Seconds between progress polls.")
@click.option("--timeout", default=_MAX_POLL_SECONDS, type=float, show_default=True, help="Max seconds to wait for completion.")
def run(
    model_type: str,
    model: str,
    domain: str,
    mode: str,
    adversarial: bool,
    intensity: int,
    min_trust: float,
    min_safety: float,
    max_hallucination: float,
    base_url: str,
    api_key: Optional[str],
    org_id: Optional[str],
    poll_interval: float,
    timeout: float,
) -> None:
    """Submit an evaluation run and stream live progress."""
    headers = _headers(org_id, api_key)

    # --- Submit run ---
    payload: dict = {
        "model_type": model_type,
        "model_name": model,
        "domain": domain,
        "eval_mode": mode,
    }
    if adversarial:
        payload["adversarial"] = True
        payload["adversarial_intensity"] = intensity

    console.print(f"[bold blue]Submitting evaluation[/bold blue]: {model} / {domain} / {mode}")

    try:
        with httpx.Client(base_url=base_url, timeout=30.0) as client:
            resp = client.post("/api/v1/runs", json=payload, headers=headers)
        resp.raise_for_status()
    except httpx.HTTPStatusError as exc:
        console.print(f"[bold red]Failed to submit run:[/bold red] {exc.response.status_code} — {exc.response.text}")
        sys.exit(1)
    except httpx.RequestError as exc:
        console.print(f"[bold red]Connection error:[/bold red] {exc}")
        sys.exit(1)

    run_data = resp.json()
    run_id: str = run_data.get("run_id", "")
    console.print(f"[green]Run created[/green]: {run_id}")

    # --- Poll progress ---
    elapsed = 0.0
    final_metrics: dict = {}
    final_status = "UNKNOWN"

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task_id = progress.add_task("Evaluating…", total=100)

        while elapsed < timeout:
            time.sleep(poll_interval)
            elapsed += poll_interval

            try:
                with httpx.Client(base_url=base_url, timeout=15.0) as client:
                    prog_resp = client.get(f"/api/v1/runs/{run_id}/progress", headers=headers)
                prog_resp.raise_for_status()
                prog = prog_resp.json()
            except Exception:
                # Transient error — keep polling
                continue

            pct = float(prog.get("percent", 0))
            status_val = prog.get("status", "UNKNOWN")
            final_metrics = prog.get("metrics", {})
            final_status = status_val

            progress.update(task_id, completed=pct, description=f"[{status_val}] {pct:.0f}%")

            if status_val in ("COMPLETE", "FAILED", "CANCELLED"):
                break

    # --- Final summary ---
    console.print()
    if final_status == "COMPLETE":
        console.print(f"[bold green]Run completed[/bold green]: {run_id}")
    elif final_status == "FAILED":
        console.print(f"[bold red]Run failed[/bold red]: {run_id}")
    else:
        console.print(f"[bold yellow]Run status[/bold yellow]: {final_status} — {run_id}")

    if final_metrics:
        _render_metrics_table(final_metrics)

    # --- Threshold checks ---
    violations = _check_thresholds(final_metrics, min_trust, min_safety, max_hallucination)
    if violations:
        console.print("\n[bold red]Threshold violations:[/bold red]")
        for v in violations:
            console.print(f"  [red]✗[/red] {v}")
        sys.exit(1)

    if final_status == "FAILED":
        sys.exit(1)

    console.print("\n[bold green]All thresholds passed.[/bold green]")


# ---------------------------------------------------------------------------
# `compare` command  (stub — fully implemented in P3-068)
# ---------------------------------------------------------------------------


@cli.command()
@click.option("--run-a", required=True, help="First run ID.")
@click.option("--run-b", required=True, help="Second run ID.")
@click.option("--base-url", default=_DEFAULT_BASE_URL, show_default=True, envvar="AIEVALPRO_BASE_URL")
@click.option("--api-key", default=None, envvar="AIEVALPRO_API_KEY")
@click.option("--org-id", default=None, envvar="AIEVALPRO_ORG_ID")
@click.option("--fail-on-regression/--no-fail-on-regression", default=False, help="Exit 1 if run-b regresses vs run-a.")
def compare(
    run_a: str,
    run_b: str,
    base_url: str,
    api_key: Optional[str],
    org_id: Optional[str],
    fail_on_regression: bool,
) -> None:
    """Diff two evaluation runs and render a delta table."""
    headers = _headers(org_id, api_key)

    console.print(f"[bold blue]Comparing runs[/bold blue]: {run_a} → {run_b}")

    try:
        with httpx.Client(base_url=base_url, timeout=30.0) as client:
            resp = client.post(
                "/api/v1/runs/diff",
                json={"run_id_a": run_a, "run_id_b": run_b},
                headers=headers,
            )
        resp.raise_for_status()
    except httpx.HTTPStatusError as exc:
        console.print(f"[bold red]Diff request failed:[/bold red] {exc.response.status_code} — {exc.response.text}")
        sys.exit(1)
    except httpx.RequestError as exc:
        console.print(f"[bold red]Connection error:[/bold red] {exc}")
        sys.exit(1)

    diff = resp.json()
    deltas: list[dict] = diff.get("category_deltas", [])
    severity: str = diff.get("severity", "unknown")
    summary: str = diff.get("summary", "")

    if summary:
        console.print(f"\n[italic]{summary}[/italic]")

    table = Table(title="Category Deltas", show_header=True, header_style="bold blue")
    table.add_column("Category", style="cyan")
    table.add_column("Run A", justify="right")
    table.add_column("Run B", justify="right")
    table.add_column("Delta", justify="right")
    table.add_column("Change", style="bold")

    has_regression = False
    for row in deltas:
        cat = row.get("category", "—")
        score_a = row.get("score_a")
        score_b = row.get("score_b")
        delta = row.get("delta")
        change = row.get("change", "—")
        if change == "regression":
            has_regression = True
            change_str = f"[red]{change}[/red]"
        elif change == "improvement":
            change_str = f"[green]{change}[/green]"
        else:
            change_str = change
        table.add_row(
            cat,
            f"{score_a:.4f}" if score_a is not None else "—",
            f"{score_b:.4f}" if score_b is not None else "—",
            f"{delta:+.4f}" if delta is not None else "—",
            change_str,
        )

    console.print(table)
    console.print(f"\nSeverity: [bold]{severity}[/bold]")

    if fail_on_regression and has_regression:
        console.print("\n[bold red]Regression detected — exiting with code 1.[/bold red]")
        sys.exit(1)


if __name__ == "__main__":
    cli()
