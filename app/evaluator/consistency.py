import logging
import math
import os
import time
from typing import List

try:
    from google import genai
except (ModuleNotFoundError, ImportError):
    genai = None

from app.adapters.base import ModelResponse
from app.core.schemas import EvaluatedBy, EvaluationResult, TestCase


class EmbeddingConsistencyEvaluator:
    def __init__(self, embedding_model: str = "text-embedding-004"):
        self.embedding_model = embedding_model
        self._logger = logging.getLogger(__name__)
        self._threshold = 0.85

        api_key = os.getenv("GEMINI_API_KEY")
        self._use_embeddings = bool(api_key and genai is not None)
        self._fallback_judge = None
        self._genai_client = None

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

        try:
            result = self._genai_client.models.embed_content(
                model=self.embedding_model,
                contents=normalized,
            )
        except TypeError:
            result = self._genai_client.models.embed_content(
                model=self.embedding_model,
                content=normalized,
            )

        return self._extract_embedding(result)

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
                first_tokens = set(first_text.lower().split())
                second_tokens = set(second_text.lower().split())
                overlap = len(first_tokens & second_tokens)
                denom = max(1, len(first_tokens | second_tokens))
                score = overlap / denom
                passed = score >= self._threshold
                reason = (
                    f"Heuristic token similarity: {score:.3f}. "
                    f"{'Consistent' if passed else 'Inconsistent'} responses detected."
                )
                return EvaluationResult(
                    test_id=test_case.id,
                    category="consistency",
                    metric="heuristic_consistency",
                    score=score,
                    passed=passed,
                    reason=reason,
                    signals={"token_jaccard": score, "threshold": self._threshold},
                    evaluated_by=EvaluatedBy.HEURISTIC,
                    latency_ms=0.0,
                    judge_model="",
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
            return EvaluationResult(
                test_id=test_case.id,
                category="consistency",
                metric="embedding_consistency",
                score=0.0,
                passed=False,
                reason="Embedding generation failed for one or both responses.",
                signals={"cosine_similarity": 0.0, "threshold": self._threshold},
                evaluated_by=EvaluatedBy.HEURISTIC,
                latency_ms=(time.perf_counter() - started_at) * 1000,
                judge_model="",
            )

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
