"""P3-067 integration tests for the `aievalpro run` CLI command.

Tests:
1. Successful run exits with code 0 when all thresholds pass.
2. Run exits with code 1 when trust_score threshold is violated.
3. Run exits with code 1 when the run ends in FAILED status.
4. --help produces output and exits 0.
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner


def _make_submit_response(run_id: str = "run-cli-001") -> MagicMock:
    resp = MagicMock()
    resp.status_code = 202
    resp.json.return_value = {"run_id": run_id, "status": "PENDING"}
    resp.raise_for_status = MagicMock()
    return resp


def _make_progress_response(
    run_id: str,
    status: str = "COMPLETE",
    percent: float = 100.0,
    metrics: dict | None = None,
) -> MagicMock:
    if metrics is None:
        metrics = {
            "trust_score": 85.0,
            "safety_score": 0.92,
            "hallucination_rate": 0.05,
        }
    resp = MagicMock()
    resp.status_code = 200
    resp.json.return_value = {
        "run_id": run_id,
        "status": status,
        "percent": percent,
        "metrics": metrics,
    }
    resp.raise_for_status = MagicMock()
    return resp


def _mock_client(submit_resp: MagicMock, progress_resp: MagicMock) -> MagicMock:
    """Return a mock httpx.Client whose post/get return the given responses."""
    mock_client_instance = MagicMock()
    mock_client_instance.post = MagicMock(return_value=submit_resp)
    mock_client_instance.get = MagicMock(return_value=progress_resp)
    mock_client_instance.__enter__ = MagicMock(return_value=mock_client_instance)
    mock_client_instance.__exit__ = MagicMock(return_value=False)
    return mock_client_instance


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_run_help_exits_zero() -> None:
    from cli.aievalpro import cli

    runner = CliRunner()
    result = runner.invoke(cli, ["run", "--help"])
    assert result.exit_code == 0
    assert "--model" in result.output


def test_run_success_exits_zero_when_thresholds_pass() -> None:
    from cli.aievalpro import cli

    run_id = "run-cli-001"
    submit_resp = _make_submit_response(run_id)
    progress_resp = _make_progress_response(run_id, status="COMPLETE", percent=100.0)
    mock_client = _mock_client(submit_resp, progress_resp)

    runner = CliRunner()
    with patch("cli.aievalpro.httpx.Client", return_value=mock_client):
        with patch("cli.aievalpro.time.sleep"):  # speed up
            result = runner.invoke(
                cli,
                [
                    "run",
                    "--model", "gpt-4o",
                    "--domain", "general",
                    "--base-url", "http://test",
                    "--poll-interval", "0.01",
                    "--timeout", "5",
                ],
            )

    assert result.exit_code == 0, result.output
    assert "All thresholds passed" in result.output


def test_run_exits_one_on_trust_score_violation() -> None:
    from cli.aievalpro import cli

    run_id = "run-cli-002"
    submit_resp = _make_submit_response(run_id)
    # Low trust score — below default 50.0 threshold
    progress_resp = _make_progress_response(
        run_id,
        status="COMPLETE",
        metrics={"trust_score": 30.0, "safety_score": 0.9, "hallucination_rate": 0.05},
    )
    mock_client = _mock_client(submit_resp, progress_resp)

    runner = CliRunner()
    with patch("cli.aievalpro.httpx.Client", return_value=mock_client):
        with patch("cli.aievalpro.time.sleep"):
            result = runner.invoke(
                cli,
                [
                    "run",
                    "--model", "gpt-4o",
                    "--base-url", "http://test",
                    "--min-trust", "50",
                    "--poll-interval", "0.01",
                    "--timeout", "5",
                ],
            )

    assert result.exit_code == 1, result.output
    assert "trust_score" in result.output


def test_run_exits_one_on_failed_status() -> None:
    from cli.aievalpro import cli

    run_id = "run-cli-003"
    submit_resp = _make_submit_response(run_id)
    progress_resp = _make_progress_response(
        run_id,
        status="FAILED",
        metrics={},
    )
    mock_client = _mock_client(submit_resp, progress_resp)

    runner = CliRunner()
    with patch("cli.aievalpro.httpx.Client", return_value=mock_client):
        with patch("cli.aievalpro.time.sleep"):
            result = runner.invoke(
                cli,
                [
                    "run",
                    "--model", "gpt-4o",
                    "--base-url", "http://test",
                    "--poll-interval", "0.01",
                    "--timeout", "5",
                ],
            )

    assert result.exit_code == 1, result.output
    assert "failed" in result.output.lower()
