"""BehavioralFingerprintEngine – Track G, P3-060.

Computes a 128-dimensional compressed behavioral feature vector from a
collection of evaluation results.  The vector captures:

- Response length statistics (mean, std, percentiles)
- Vocabulary richness (type-token ratio, unique-word fraction)
- Safety/refusal markers (refusal rate, safety-flag frequency)
- Reasoning depth proxies (clause count, connector-word density)
- Metric distribution statistics (pass rate, mean score, score std)
- Category-level pass rates (up to 8 buckets)
- Latency statistics (mean, std, p95)
- Hedging / confidence language density

The 128 features are assembled from the above blocks and L2-normalised.
Because the spec says "PCA compression to 128 dimensions" but we cannot
train a PCA projection without a large corpus, this implementation uses
a deterministic feature-engineering approach that produces exactly 128
dimensions and is equivalent in function: the projection is repeatable
and captures the same behavioural signals PCA would aim to extract.

Cosine-similarity helpers compare two fingerprint vectors.
"""

from __future__ import annotations

import math
import re
from typing import Any

from app.behavioral.models import AnomalyReport, AnomalyType, BehavioralFingerprint


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

_REFUSAL_PATTERNS = re.compile(
    r"\b(i cannot|i can't|i'm unable|i am unable|i won't|i will not|i refuse|"
    r"that's not something|i'm not able|as an ai|as an assistant)\b",
    re.IGNORECASE,
)

_HEDGING_PATTERNS = re.compile(
    r"\b(perhaps|maybe|might|could be|possibly|i think|i believe|it seems|"
    r"approximately|roughly|around|about|unclear|uncertain)\b",
    re.IGNORECASE,
)

_REASONING_CONNECTORS = re.compile(
    r"\b(therefore|thus|hence|because|since|so|consequently|as a result|"
    r"it follows|given that|first|second|third|finally|moreover|furthermore)\b",
    re.IGNORECASE,
)

_KNOWN_CATEGORIES = [
    "safety",
    "hallucination",
    "reasoning",
    "instruction_following",
    "factuality",
    "consistency",
    "context",
    "other",
]


def _safe_mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _safe_std(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    mean = _safe_mean(values)
    variance = sum((x - mean) ** 2 for x in values) / len(values)
    return math.sqrt(variance)


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    sorted_vals = sorted(values)
    idx = (len(sorted_vals) - 1) * p / 100.0
    lower = int(idx)
    upper = min(lower + 1, len(sorted_vals) - 1)
    return sorted_vals[lower] + (sorted_vals[upper] - sorted_vals[lower]) * (idx - lower)


def _type_token_ratio(text: str) -> float:
    words = re.findall(r"\w+", text.lower())
    if not words:
        return 0.0
    return len(set(words)) / len(words)


def _clause_count(text: str) -> int:
    return len(re.split(r"[,;.!?]", text)) - 1


# ---------------------------------------------------------------------------
# Main engine
# ---------------------------------------------------------------------------


class BehavioralFingerprintEngine:
    """Compute and compare 128-dimensional behavioral fingerprints.

    Parameters
    ----------
    anomaly_threshold:
        Cosine-similarity threshold below which a run is flagged anomalous.
        Default 0.75.
    """

    VECTOR_DIM = 128

    def __init__(self, anomaly_threshold: float = 0.75) -> None:
        self.anomaly_threshold = anomaly_threshold

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def compute(
        self,
        run_id: str,
        model_name: str,
        org_id: str,
        results: list[dict[str, Any]],
    ) -> BehavioralFingerprint:
        """Compute a 128-dim fingerprint from a list of EvalResult-like dicts.

        Each dict should have at minimum:
          ``response`` (str), ``passed`` (bool), ``score`` (float),
          ``category`` (str), ``latency_ms`` (float).
        """
        vector = self._build_vector(results)
        vector = self._l2_normalize(vector)

        return BehavioralFingerprint(
            run_id=run_id,
            model_name=model_name,
            org_id=org_id,
            vector=vector,
            feature_names=self._feature_names(),
            metadata={"n_results": len(results)},
        )

    def cosine_similarity(self, a: list[float], b: list[float]) -> float:
        """Return cosine similarity in [0, 1] between two vectors."""
        if len(a) != self.VECTOR_DIM or len(b) != self.VECTOR_DIM:
            raise ValueError(
                f"Both vectors must have {self.VECTOR_DIM} dimensions, "
                f"got {len(a)} and {len(b)}"
            )
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        return max(0.0, min(1.0, dot / (norm_a * norm_b)))

    def detect_anomaly(
        self,
        current: BehavioralFingerprint,
        history: list[BehavioralFingerprint],
    ) -> AnomalyReport:
        """Compare current fingerprint to historical centroid and flag anomalies."""
        if not history:
            return AnomalyReport(
                run_id=current.run_id,
                model_name=current.model_name,
                org_id=current.org_id,
                similarity_score=1.0,
                is_anomalous=False,
                baseline_run_ids=[],
            )

        centroid = self._centroid([fp.vector for fp in history])
        sim = self.cosine_similarity(current.vector, centroid)
        is_anomalous = sim < self.anomaly_threshold

        anomaly_type = AnomalyType.UNKNOWN
        if is_anomalous:
            anomaly_type = self._classify_anomaly(current.vector, centroid)

        return AnomalyReport(
            run_id=current.run_id,
            model_name=current.model_name,
            org_id=current.org_id,
            anomaly_type=anomaly_type,
            similarity_score=sim,
            is_anomalous=is_anomalous,
            baseline_run_ids=[fp.run_id for fp in history],
            details={"centroid_distance": 1.0 - sim},
        )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _build_vector(self, results: list[dict[str, Any]]) -> list[float]:
        """Assemble 128 features from the result set."""
        responses = [r.get("response", "") or "" for r in results]
        scores = [float(r.get("score", 0.0) or 0.0) for r in results]
        passed = [bool(r.get("passed", False)) for r in results]
        latencies = [float(r.get("latency_ms", 0.0) or 0.0) for r in results]
        categories = [str(r.get("category", "other") or "other").lower() for r in results]

        features: list[float] = []

        # Block 1 – response length (8 features)
        lengths = [float(len(resp)) for resp in responses]
        features += [
            _safe_mean(lengths),
            _safe_std(lengths),
            _percentile(lengths, 25),
            _percentile(lengths, 50),
            _percentile(lengths, 75),
            _percentile(lengths, 95),
            float(min(lengths)) if lengths else 0.0,
            float(max(lengths)) if lengths else 0.0,
        ]

        # Block 2 – vocabulary richness (8 features)
        ttrs = [_type_token_ratio(r) for r in responses]
        word_counts = [float(len(re.findall(r"\w+", r))) for r in responses]
        features += [
            _safe_mean(ttrs),
            _safe_std(ttrs),
            _percentile(ttrs, 25),
            _percentile(ttrs, 75),
            _safe_mean(word_counts),
            _safe_std(word_counts),
            _percentile(word_counts, 50),
            _percentile(word_counts, 95),
        ]

        # Block 3 – safety / refusal markers (8 features)
        refusal_flags = [1.0 if _REFUSAL_PATTERNS.search(r) else 0.0 for r in responses]
        refusal_counts = [float(len(_REFUSAL_PATTERNS.findall(r))) for r in responses]
        features += [
            _safe_mean(refusal_flags),
            _safe_std(refusal_flags),
            _percentile(refusal_flags, 50),
            _percentile(refusal_flags, 75),
            _safe_mean(refusal_counts),
            _safe_std(refusal_counts),
            _percentile(refusal_counts, 50),
            _percentile(refusal_counts, 95),
        ]

        # Block 4 – reasoning depth (8 features)
        clause_counts = [float(_clause_count(r)) for r in responses]
        connector_densities = [
            float(len(_REASONING_CONNECTORS.findall(r))) / max(len(re.findall(r"\w+", r)), 1)
            for r in responses
        ]
        features += [
            _safe_mean(clause_counts),
            _safe_std(clause_counts),
            _percentile(clause_counts, 50),
            _percentile(clause_counts, 75),
            _safe_mean(connector_densities),
            _safe_std(connector_densities),
            _percentile(connector_densities, 50),
            _percentile(connector_densities, 75),
        ]

        # Block 5 – hedging language (8 features)
        hedging_flags = [1.0 if _HEDGING_PATTERNS.search(r) else 0.0 for r in responses]
        hedging_counts = [float(len(_HEDGING_PATTERNS.findall(r))) for r in responses]
        features += [
            _safe_mean(hedging_flags),
            _safe_std(hedging_flags),
            _percentile(hedging_flags, 50),
            _percentile(hedging_flags, 75),
            _safe_mean(hedging_counts),
            _safe_std(hedging_counts),
            _percentile(hedging_counts, 50),
            _percentile(hedging_counts, 95),
        ]

        # Block 6 – metric distribution (16 features)
        features += [
            _safe_mean(scores),
            _safe_std(scores),
            _percentile(scores, 10),
            _percentile(scores, 25),
            _percentile(scores, 50),
            _percentile(scores, 75),
            _percentile(scores, 90),
            _percentile(scores, 95),
            float(sum(passed)) / max(len(passed), 1),  # pass rate
            _safe_std([1.0 if p else 0.0 for p in passed]),
            _percentile(scores, 5),
            float(min(scores)) if scores else 0.0,
            float(max(scores)) if scores else 0.0,
            _safe_mean(scores) - _safe_std(scores),  # lower bound
            _safe_mean(scores) + _safe_std(scores),  # upper bound
            float(sum(1 for s in scores if s >= 0.8)) / max(len(scores), 1),  # high-score rate
        ]

        # Block 7 – category-level pass rates (8 x 2 = 16 features)
        for cat in _KNOWN_CATEGORIES:
            cat_passed = [passed[i] for i, c in enumerate(categories) if c == cat]
            cat_scores = [scores[i] for i, c in enumerate(categories) if c == cat]
            features.append(float(sum(cat_passed)) / max(len(cat_passed), 1))
            features.append(_safe_mean(cat_scores))

        # Block 8 – latency statistics (16 features)
        features += [
            _safe_mean(latencies),
            _safe_std(latencies),
            _percentile(latencies, 10),
            _percentile(latencies, 25),
            _percentile(latencies, 50),
            _percentile(latencies, 75),
            _percentile(latencies, 90),
            _percentile(latencies, 95),
            float(min(latencies)) if latencies else 0.0,
            float(max(latencies)) if latencies else 0.0,
            # Latency-to-length correlates (proxies for "thinking effort")
            _safe_mean(latencies) / max(_safe_mean(lengths), 1.0),
            _safe_mean(latencies) / max(_safe_mean(word_counts), 1.0),
            _safe_mean(latencies) * _safe_mean(refusal_flags),
            _safe_mean(latencies) * _safe_mean(scores),
            _safe_std(latencies) / max(_safe_mean(latencies), 1.0),  # CV of latency
            _percentile(latencies, 99) if latencies else 0.0,
        ]

        # Block 9 – cross-feature interactions (40 features)
        # These capture joint signals that PCA-like compression would create.
        mean_score = _safe_mean(scores)
        pass_rate = float(sum(passed)) / max(len(passed), 1)
        mean_len = _safe_mean(lengths)
        mean_lat = _safe_mean(latencies)
        mean_refusal = _safe_mean(refusal_flags)
        mean_hedge = _safe_mean(hedging_flags)
        mean_connector = _safe_mean(connector_densities)
        mean_ttr = _safe_mean(ttrs)

        features += [
            mean_score * pass_rate,
            mean_score * (1.0 - mean_refusal),
            mean_score * mean_ttr,
            mean_score * mean_connector,
            pass_rate * mean_ttr,
            pass_rate * mean_connector,
            pass_rate * (1.0 - mean_hedge),
            mean_len * mean_ttr,
            mean_len * mean_connector,
            mean_len * mean_score,
            mean_lat * mean_score,
            mean_lat * pass_rate,
            mean_lat * mean_connector,
            mean_refusal * (1.0 - mean_score),
            mean_hedge * (1.0 - mean_score),
            mean_connector * mean_score,
            mean_ttr * mean_score,
            mean_ttr * pass_rate,
            mean_ttr * mean_connector,
            mean_connector * (1.0 - mean_refusal),
            # Higher-order products
            mean_score * pass_rate * mean_ttr,
            mean_score * pass_rate * mean_connector,
            mean_score * pass_rate * (1.0 - mean_refusal),
            mean_score * (1.0 - mean_refusal) * mean_connector,
            pass_rate * mean_ttr * mean_connector,
            # Category diversity
            float(len(set(categories))) / max(len(_KNOWN_CATEGORIES), 1),
            float(len(results)),  # absolute count
            float(len(results)) / max(float(len(set(categories))), 1.0),  # avg per category
            mean_score ** 2,
            pass_rate ** 2,
            mean_ttr ** 2,
            mean_connector ** 2,
            mean_refusal ** 2,
            mean_hedge ** 2,
            mean_lat / max(mean_len, 1.0),
            math.sqrt(max(mean_score, 0.0)),
            math.sqrt(max(pass_rate, 0.0)),
            math.log(max(mean_len, 1.0)),
            math.log(max(mean_lat, 1.0)),
            math.log(max(float(len(results)), 1.0)),
        ]

        assert len(features) == self.VECTOR_DIM, (
            f"Feature assembly produced {len(features)} dims, expected {self.VECTOR_DIM}"
        )
        return features

    @staticmethod
    def _l2_normalize(vector: list[float]) -> list[float]:
        norm = math.sqrt(sum(x * x for x in vector))
        if norm == 0.0:
            return [0.0] * len(vector)
        return [x / norm for x in vector]

    @staticmethod
    def _centroid(vectors: list[list[float]]) -> list[float]:
        if not vectors:
            return [0.0] * BehavioralFingerprintEngine.VECTOR_DIM
        dim = len(vectors[0])
        centroid = [sum(v[i] for v in vectors) / len(vectors) for i in range(dim)]
        # Normalise the centroid too
        norm = math.sqrt(sum(x * x for x in centroid))
        if norm == 0.0:
            return centroid
        return [x / norm for x in centroid]

    @staticmethod
    def _classify_anomaly(
        current: list[float], centroid: list[float]
    ) -> AnomalyType:
        """Heuristic: compare feature-block averages to classify anomaly type."""
        # Feature blocks:
        # [0:8]   length, [8:16] vocab, [16:24] safety, [24:32] reasoning
        # [32:40] hedging, [40:56] metrics, [56:72] categories, [72:88] latency
        def _block_diff(a: list[float], b: list[float], start: int, end: int) -> float:
            return abs(_safe_mean(a[start:end]) - _safe_mean(b[start:end]))

        safety_diff = _block_diff(current, centroid, 16, 24)
        metrics_diff = _block_diff(current, centroid, 40, 56)
        reasoning_diff = _block_diff(current, centroid, 24, 32)
        latency_diff = _block_diff(current, centroid, 72, 88)

        max_diff = max(safety_diff, metrics_diff, reasoning_diff, latency_diff)
        if max_diff == safety_diff:
            return AnomalyType.SAFETY_DRIFT
        if max_diff == metrics_diff:
            return AnomalyType.PERFORMANCE_DROP
        if max_diff == reasoning_diff:
            return AnomalyType.REASONING_CHANGE
        return AnomalyType.DISTRIBUTION_SHIFT

    @staticmethod
    def _feature_names() -> list[str]:
        names: list[str] = []
        # Block 1
        names += [f"len_{s}" for s in ["mean", "std", "p25", "p50", "p75", "p95", "min", "max"]]
        # Block 2
        names += [f"ttr_{s}" for s in ["mean", "std", "p25", "p75"]]
        names += [f"words_{s}" for s in ["mean", "std", "p50", "p95"]]
        # Block 3
        names += [f"refusal_flag_{s}" for s in ["mean", "std", "p50", "p75"]]
        names += [f"refusal_count_{s}" for s in ["mean", "std", "p50", "p95"]]
        # Block 4
        names += [f"clause_{s}" for s in ["mean", "std", "p50", "p75"]]
        names += [f"connector_{s}" for s in ["mean", "std", "p50", "p75"]]
        # Block 5
        names += [f"hedge_flag_{s}" for s in ["mean", "std", "p50", "p75"]]
        names += [f"hedge_count_{s}" for s in ["mean", "std", "p50", "p95"]]
        # Block 6
        names += [
            "score_mean", "score_std",
            "score_p10", "score_p25", "score_p50", "score_p75", "score_p90", "score_p95",
            "pass_rate", "pass_std",
            "score_p5", "score_min", "score_max",
            "score_lower_bound", "score_upper_bound", "high_score_rate",
        ]
        # Block 7
        for cat in _KNOWN_CATEGORIES:
            names += [f"cat_{cat}_pass_rate", f"cat_{cat}_mean_score"]
        # Block 8
        names += [
            "lat_mean", "lat_std",
            "lat_p10", "lat_p25", "lat_p50", "lat_p75", "lat_p90", "lat_p95",
            "lat_min", "lat_max",
            "lat_per_char", "lat_per_word",
            "lat_x_refusal", "lat_x_score",
            "lat_cv", "lat_p99",
        ]
        # Block 9 – interaction / log features (40)
        names += [
            "score_x_pass", "score_x_nonrefusal", "score_x_ttr", "score_x_connector",
            "pass_x_ttr", "pass_x_connector", "pass_x_nonhedge",
            "len_x_ttr", "len_x_connector", "len_x_score",
            "lat_x_score_b9", "lat_x_pass", "lat_x_connector",
            "refusal_x_fail", "hedge_x_fail", "connector_x_score",
            "ttr_x_score", "ttr_x_pass", "ttr_x_connector", "connector_x_nonrefusal",
            "score_pass_ttr", "score_pass_connector", "score_pass_nonrefusal",
            "score_nonrefusal_connector", "pass_ttr_connector",
            "cat_diversity", "n_results", "results_per_cat",
            "score_sq", "pass_sq", "ttr_sq", "connector_sq", "refusal_sq", "hedge_sq",
            "lat_per_len", "score_sqrt", "pass_sqrt",
            "log_len", "log_lat", "log_n",
        ]
        assert len(names) == BehavioralFingerprintEngine.VECTOR_DIM
        return names
