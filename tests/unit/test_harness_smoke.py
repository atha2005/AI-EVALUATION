"""P3-005: Smoke test verifying the test harness fixtures are usable."""

from __future__ import annotations

import pytest


def test_fake_adapter_interface(fake_adapter):
    """FakeAdapter implements the BaseAdapter interface."""
    from app.adapters.base import BaseAdapter
    assert isinstance(fake_adapter, BaseAdapter)
    assert fake_adapter.model_name() == "fake-model"


def test_fake_adapter_call_is_async(fake_adapter):
    """FakeAdapter.call returns a coroutine."""
    import asyncio
    coro = fake_adapter.call("hello")
    assert asyncio.iscoroutine(coro)
    asyncio.get_event_loop().run_until_complete(coro)


def test_fake_adapter_returns_expected_text(fake_adapter):
    """FakeAdapter returns its configured canned text."""
    import asyncio
    response = asyncio.get_event_loop().run_until_complete(fake_adapter.call("hello"))
    assert response.text == "fake model response"
    assert response.error is None


def test_fake_adapter_tracks_call_count(fake_adapter):
    import asyncio
    asyncio.get_event_loop().run_until_complete(fake_adapter.call("a"))
    asyncio.get_event_loop().run_until_complete(fake_adapter.call("b"))
    assert fake_adapter.call_count == 2


def test_fake_judge_interface(fake_judge):
    """FakeJudge returns an EvaluationResult with the expected fields."""
    from app.core.schemas import EvaluationResult, EvaluatedBy
    from unittest.mock import MagicMock

    test_case = MagicMock()
    test_case.id = "t1"
    test_case.category = "accuracy"
    response = MagicMock()

    result = fake_judge.evaluate(test_case, response)
    assert isinstance(result, EvaluationResult)
    assert result.score == 1.0
    assert result.passed is True
    assert result.evaluated_by == EvaluatedBy.LLM_JUDGE


def test_fake_judge_tracks_evaluate_count(fake_judge):
    from unittest.mock import MagicMock
    tc, resp = MagicMock(), MagicMock()
    tc.id = "t1"
    tc.category = "accuracy"
    fake_judge.evaluate(tc, resp)
    fake_judge.evaluate(tc, resp)
    assert fake_judge.evaluate_count == 2


def test_fake_storage_dir_is_isolated(fake_storage_dir):
    """fake_storage_dir does not point to the real storage directory."""
    import pathlib
    real_storage = pathlib.Path("storage").resolve()
    assert fake_storage_dir.resolve() != real_storage
    assert fake_storage_dir.exists()
