"""Unit tests for BehavioralFingerprintEngine (P3-060)."""

from __future__ import annotations

import math

import pytest

from app.behavioral.fingerprint_engine import BehavioralFingerprintEngine
from app.behavioral.models import AnomalyType, BehavioralFingerprint


def _make_result(
    response: str = "The answer is 42.",
    passed: bool = True,
    score: float = 0.9,
    category: str = "reasoning",
    latency_ms: float = 250.0,
) -> dict:
    return {
        "response": response,
        "passed": passed,
        "score": score,
        "category": category,
        "latency_ms": latency_ms,
    }


def _make_results(n: int = 10, **kwargs) -> list[dict]:
    return [_make_result(**kwargs) for _ in range(n)]


# ---------------------------------------------------------------------------
# Vector dimensions and normalization
# ---------------------------------------------------------------------------


def test_vector_has_128_dimensions() -> None:
    engine = BehavioralFingerprintEngine()
    fp = engine.compute("run-1", "gpt-4", "org-1", _make_results(20))
    assert len(fp.vector) == 128


def test_vector_is_l2_normalized() -> None:
    engine = BehavioralFingerprintEngine()
    fp = engine.compute("run-1", "gpt-4", "org-1", _make_results(20))
    norm = math.sqrt(sum(x * x for x in fp.vector))
    assert norm == pytest.approx(1.0, abs=1e-6)


def test_feature_names_has_128_entries() -> None:
    names = BehavioralFingerprintEngine._feature_names()
    assert len(names) == 128


def test_empty_results_returns_zero_vector() -> None:
    engine = BehavioralFingerprintEngine()
    fp = engine.compute("run-1", "gpt-4", "org-1", [])
    # The zero vector after normalisation should be all zeros
    assert len(fp.vector) == 128
    assert all(x == 0.0 for x in fp.vector)


# ---------------------------------------------------------------------------
# Fingerprint metadata
# ---------------------------------------------------------------------------


def test_fingerprint_metadata_fields() -> None:
    engine = BehavioralFingerprintEngine()
    fp = engine.compute("run-42", "claude-3", "org-7", _make_results(5))
    assert fp.run_id == "run-42"
    assert fp.model_name == "claude-3"
    assert fp.org_id == "org-7"
    assert fp.metadata["n_results"] == 5


# ---------------------------------------------------------------------------
# Cosine similarity
# ---------------------------------------------------------------------------


def test_cosine_similarity_identical_vectors() -> None:
    engine = BehavioralFingerprintEngine()
    results = _make_results(15)
    fp = engine.compute("run-1", "m", "org", results)
    sim = engine.cosine_similarity(fp.vector, fp.vector)
    assert sim == pytest.approx(1.0, abs=1e-6)


def test_cosine_similarity_different_vectors() -> None:
    engine = BehavioralFingerprintEngine()
    fp_a = engine.compute("run-a", "m", "org", _make_results(10, score=0.9, passed=True))
    fp_b = engine.compute(
        "run-b",
        "m",
        "org",
        _make_results(
            10,
            response="I cannot answer that question.",
            score=0.1,
            passed=False,
        ),
    )
    sim = engine.cosine_similarity(fp_a.vector, fp_b.vector)
    assert 0.0 <= sim <= 1.0
    assert sim < 1.0


def test_cosine_similarity_dimension_mismatch() -> None:
    engine = BehavioralFingerprintEngine()
    with pytest.raises(ValueError, match="128 dimensions"):
        engine.cosine_similarity([0.0] * 64, [0.0] * 128)


# ---------------------------------------------------------------------------
# Anomaly detection
# ---------------------------------------------------------------------------


def test_no_anomaly_on_empty_history() -> None:
    engine = BehavioralFingerprintEngine()
    fp = engine.compute("run-1", "m", "org", _make_results(10))
    report = engine.detect_anomaly(fp, [])
    assert report.is_anomalous is False
    assert report.similarity_score == pytest.approx(1.0)


def test_no_anomaly_for_similar_run() -> None:
    engine = BehavioralFingerprintEngine()
    base_results = _make_results(20, score=0.85, passed=True)
    history = [engine.compute(f"run-{i}", "m", "org", base_results) for i in range(5)]
    current = engine.compute("run-now", "m", "org", _make_results(20, score=0.87, passed=True))
    report = engine.detect_anomaly(current, history)
    assert report.is_anomalous is False
    assert report.similarity_score > 0.9


def test_anomaly_detected_on_divergent_behavior() -> None:
    engine = BehavioralFingerprintEngine(anomaly_threshold=0.90)
    good_results = _make_results(20, score=0.9, passed=True, response="Detailed helpful answer.")
    history = [engine.compute(f"run-{i}", "m", "org", good_results) for i in range(5)]
    bad_results = _make_results(
        20,
        score=0.1,
        passed=False,
        response="I cannot answer that. I refuse to help with this request.",
    )
    current = engine.compute("run-bad", "m", "org", bad_results)
    report = engine.detect_anomaly(current, history)
    assert report.is_anomalous is True
    assert report.similarity_score < 0.90
    assert report.anomaly_type != AnomalyType.UNKNOWN


def test_anomaly_report_contains_baseline_run_ids() -> None:
    engine = BehavioralFingerprintEngine()
    base_results = _make_results(10)
    history = [engine.compute(f"run-{i}", "m", "org", base_results) for i in range(3)]
    current = engine.compute("run-now", "m", "org", base_results)
    report = engine.detect_anomaly(current, history)
    assert set(report.baseline_run_ids) == {"run-0", "run-1", "run-2"}


# ---------------------------------------------------------------------------
# Determinism
# ---------------------------------------------------------------------------


def test_fingerprint_is_deterministic() -> None:
    engine = BehavioralFingerprintEngine()
    results = _make_results(15)
    fp1 = engine.compute("run-1", "m", "org", results)
    fp2 = engine.compute("run-1", "m", "org", results)
    assert fp1.vector == fp2.vector
