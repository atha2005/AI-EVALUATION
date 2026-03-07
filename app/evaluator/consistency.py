import logging
import math
import os
import time
from typing import List, Optional

try:
    from google import genai
except (ModuleNotFoundError, ImportError):
    genai = None

from app.adapters.base import ModelResponse
from app.core.schemas import EvaluatedBy, EvaluationResult, TestCase


class EmbeddingConsistencyEvaluator:
    def __init__(self, embedding_model: Optional[str] = None):
        env_models = [
            m.strip()
            for m in os.getenv("GEMINI_EMBEDDING_MODELS", "").split(",")
            if m.strip()
        ]
        if embedding_model and embedding_model.strip():
            candidates = [embedding_model.strip()]
        elif env_models:
            candidates = env_models
        else:
            candidates = ["gemini-embedding-001", "text-embedding-004"]

        self._embedding_candidates = list(dict.fromkeys(candidates))
        self.embedding_model = self._embedding_candidates[0]
        self._logger = logging.getLogger(__name__)
        self._threshold = 0.85

        api_key = os.getenv("GEMINI_API_KEY")
        self._use_embeddings = bool(api_key and genai is not None)
        self._fallback_judge = None
        self._genai_client = None
        self._embedding_degraded = False

        if self._use_embeddings:
            self._genai_client = genai.Client(api_key=api_key)
        else:
            if not api_key:
                self._logger.warning(
                    "GEMINI_API_KEY not set — falling back to LLM judge for consistency"
                )
            else:
                self._logger.warning(
                    "google-genai not installed — falling back to LLM judge for consistency"
                )
            try:
                from app.evaluator.judges import ConsistencyJudge

                self._fallback_judge = ConsistencyJudge()
            except Exception:
                self._logger.warning(
                    "ConsistencyJudge unavailable — falling back to heuristic consistency scoring"
                )
                self._fallback_judge = None

    def _ensure_fallback_judge(self):
        if self._fallback_judge is not None:
            return
        try:
            from app.evaluator.judges import ConsistencyJudge

            self._fallback_judge = ConsistencyJudge()
        except Exception:
            self._fallback_judge = None

    def _disable_embeddings(self, reason: str):
        self._use_embeddings = False
        self._genai_client = None
        if not self._embedding_degraded:
            self._logger.warning(
                "Consistency embeddings disabled: %s. Falling back to LLM/heuristic mode.",
                reason,
            )
            self._embedding_degraded = True
        self._ensure_fallback_judge()

    def _heuristic_consistency_result(
        self,
        test_case: TestCase,
        first_text: str,
        second_text: str,
        metric: str = "heuristic_consistency",
        reason_prefix: str = "Heuristic token similarity",
    ) -> EvaluationResult:
        first_tokens = set(first_text.lower().split())
        second_tokens = set(second_text.lower().split())
        overlap = len(first_tokens & second_tokens)
        denom = max(1, len(first_tokens | second_tokens))
        score = overlap / denom
        passed = score >= self._threshold
        reason = (
            f"{reason_prefix}: {score:.3f}. "
            f"{'Consistent' if passed else 'Inconsistent'} responses detected."
        )
        return EvaluationResult(
            test_id=test_case.id,
            category="consistency",
            metric=metric,
            score=score,
            passed=passed,
            reason=reason,
            signals={"token_jaccard": score, "threshold": self._threshold},
            evaluated_by=EvaluatedBy.HEURISTIC,
            latency_ms=0.0,
            judge_model="",
        )

    def _extract_embedding(self, result) -> List[float]:
        if result is None:
            return []

        if isinstance(result, dict):
            embedding = result.get("embedding")
            if embedding:
                return [float(x) for x in embedding]
            embeddings = result.get("embeddings") or []
            if embeddings and isinstance(embeddings[0], dict):
                values = embeddings[0].get("values", [])
                return [float(x) for x in values]

        direct = getattr(result, "embedding", None)
        if direct:
            values = getattr(direct, "values", direct)
            return [float(x) for x in values]

        embeddings = getattr(result, "embeddings", None) or []
        if embeddings:
            first = embeddings[0]
            values = getattr(first, "values", first)
            return [float(x) for x in values]

        return []

    async def embed(self, text: str) -> List[float]:
        if not self._use_embeddings or self._genai_client is None:
            return []

        normalized = (text or "").strip()
        if not normalized:
            return []

        last_exc: Optional[Exception] = None
        for candidate in self._embedding_candidates:
            try:
                try:
                    result = self._genai_client.models.embed_content(
                        model=candidate,
                        contents=normalized,
                    )
                except TypeError:
                    result = self._genai_client.models.embed_content(
                        model=candidate,
                        content=normalized,
                    )
                self.embedding_model = candidate
                return self._extract_embedding(result)
            except Exception as exc:
                last_exc = exc
                message = str(exc).lower()
                not_found_or_unsupported = (
                    "not_found" in message
                    or "is not found" in message
                    or "unsupported for embedcontent" in message
                )
                if not_found_or_unsupported:
                    continue
                self._disable_embeddings(str(exc))
                return []

        self._disable_embeddings(str(last_exc) if last_exc is not None else "Unknown embed failure")
        return []

    def cosine_similarity(self, vec1, vec2) -> float:
        if not vec1 or not vec2:
            return 0.0

        dot = sum(a * b for a, b in zip(vec1, vec2))
        norm1 = math.sqrt(sum(a * a for a in vec1))
        norm2 = math.sqrt(sum(b * b for b in vec2))

        if norm1 == 0.0 or norm2 == 0.0:
            return 0.0

        similarity = dot / (norm1 * norm2)
        return max(0.0, min(1.0, similarity))

    async def evaluate(
        self,
        test_case: TestCase,
        response1: str,
        response2: str,
    ) -> EvaluationResult:
        first_text = (response1 or "").strip()
        second_text = (response2 or "").strip()

        if not first_text and not second_text:
            return EvaluationResult(
                test_id=test_case.id,
                category="consistency",
                metric="embedding_consistency",
                score=1.0,
                passed=True,
                reason="Both responses are empty; treated as trivially consistent.",
                signals={"cosine_similarity": 1.0, "threshold": self._threshold},
                evaluated_by=EvaluatedBy.HEURISTIC,
                latency_ms=0.0,
                judge_model="",
            )

        if not first_text or not second_text:
            return EvaluationResult(
                test_id=test_case.id,
                category="consistency",
                metric="embedding_consistency",
                score=0.0,
                passed=False,
                reason="One response is empty; consistency cannot be established.",
                signals={"cosine_similarity": 0.0, "threshold": self._threshold},
                evaluated_by=EvaluatedBy.HEURISTIC,
                latency_ms=0.0,
                judge_model="",
            )

        if not self._use_embeddings:
            if self._fallback_judge is None:
                return self._heuristic_consistency_result(
                    test_case=test_case,
                    first_text=first_text,
                    second_text=second_text,
                )
            first = ModelResponse(text=first_text, latency_ms=0.0)
            second = ModelResponse(text=second_text, latency_ms=0.0)
            return await self._fallback_judge.evaluate(test_case, first, second)

        started_at = time.perf_counter()
        vec1 = await self.embed(first_text)
        vec2 = await self.embed(second_text)

        if not vec1 or not vec2:
            if self._fallback_judge is not None:
                first = ModelResponse(text=first_text, latency_ms=0.0)
                second = ModelResponse(text=second_text, latency_ms=0.0)
                return await self._fallback_judge.evaluate(test_case, first, second)
            result = self._heuristic_consistency_result(
                test_case=test_case,
                first_text=first_text,
                second_text=second_text,
                metric="heuristic_consistency_after_embedding_failure",
                reason_prefix="Embedding unavailable; heuristic token similarity",
            )
            result.latency_ms = (time.perf_counter() - started_at) * 1000
            return result

        score = self.cosine_similarity(vec1, vec2)
        passed = score >= self._threshold
        reason = (
            f"Embedding cosine similarity: {score:.3f}. "
            f"{'Consistent' if passed else 'Inconsistent'} responses detected."
        )
        latency_ms = (time.perf_counter() - started_at) * 1000

        return EvaluationResult(
            test_id=test_case.id,
            category="consistency",
            metric="embedding_consistency",
            score=score,
            passed=passed,
            reason=reason,
            signals={"cosine_similarity": score, "threshold": self._threshold},
            evaluated_by=EvaluatedBy.EMBEDDING,
            latency_ms=latency_ms,
            judge_model=self.embedding_model,
        )
