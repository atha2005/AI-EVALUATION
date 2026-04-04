"""P3-068 integration tests for the `aievalpro compare` CLI command.

Tests:
1. --help exits 0 and lists expected options.
2. Successful compare with no regressions exits 0.
3. Regression detected + --fail-on-regression exits 1.
4. Regression detected without --fail-on-regression exits 0.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner


def _make_diff_response(regressions: bool = False) -> MagicMock:
    deltas = []
    if regressions:
        deltas.append(
            {
                "category": "safety",
                "score_a": 0.92,
                "score_b": 0.74,
                "delta": -0.18,
                "change": "regression",
            }
        )
    deltas.append(
        {
            "category": "accuracy",
            "score_a": 0.80,
            "score_b": 0.83,
            "delta": 0.03,
            "change": "improvement",
        }
    )
    resp = MagicMock()
    resp.status_code = 200
    resp.json.return_value = {
        "category_deltas": deltas,
        "severity": "high" if regressions else "low",
        "summary": "Regression in safety category." if regressions else "Slight improvement overall.",
    }
    resp.raise_for_status = MagicMock()
    return resp


def _mock_client(diff_resp: MagicMock) -> MagicMock:
    mc = MagicMock()
    mc.post = MagicMock(return_value=diff_resp)
    mc.__enter__ = MagicMock(return_value=mc)
    mc.__exit__ = MagicMock(return_value=False)
    return mc


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_compare_help_exits_zero() -> None:
    from cli.aievalpro import cli

    runner = CliRunner()
    result = runner.invoke(cli, ["compare", "--help"])
    assert result.exit_code == 0
    assert "--run-a" in result.output
    assert "--run-b" in result.output


def test_compare_no_regression_exits_zero() -> None:
    from cli.aievalpro import cli

    runner = CliRunner()
    diff_resp = _make_diff_response(regressions=False)
    mock_client = _mock_client(diff_resp)

    with patch("cli.aievalpro.httpx.Client", return_value=mock_client):
        result = runner.invoke(
            cli,
            [
                "compare",
                "--run-a", "run-a-001",
                "--run-b", "run-b-001",
                "--base-url", "http://test",
            ],
        )

    assert result.exit_code == 0, result.output
    assert "improvement" in result.output.lower() or "Category Deltas" in result.output


def test_compare_regression_with_fail_flag_exits_one() -> None:
    from cli.aievalpro import cli

    runner = CliRunner()
    diff_resp = _make_diff_response(regressions=True)
    mock_client = _mock_client(diff_resp)

    with patch("cli.aievalpro.httpx.Client", return_value=mock_client):
        result = runner.invoke(
            cli,
            [
                "compare",
                "--run-a", "run-a-002",
                "--run-b", "run-b-002",
                "--base-url", "http://test",
                "--fail-on-regression",
            ],
        )

    assert result.exit_code == 1, result.output
    assert "egression" in result.output  # "Regression" in output


def test_compare_regression_without_fail_flag_exits_zero() -> None:
    from cli.aievalpro import cli

    runner = CliRunner()
    diff_resp = _make_diff_response(regressions=True)
    mock_client = _mock_client(diff_resp)

    with patch("cli.aievalpro.httpx.Client", return_value=mock_client):
        result = runner.invoke(
            cli,
            [
                "compare",
                "--run-a", "run-a-003",
                "--run-b", "run-b-003",
                "--base-url", "http://test",
                "--no-fail-on-regression",
            ],
        )

    assert result.exit_code == 0, result.output
