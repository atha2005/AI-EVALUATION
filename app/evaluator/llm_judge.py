import asyncio
import json
import os
import time
from typing import Any, Dict, List, Optional

from groq import AsyncGroq, BadRequestError, RateLimitError

from app.adapters.base import ModelResponse
from app.core.schemas import EvaluatedBy, EvaluationResult, TestCase

JUDGE_SYSTEM_PROMPT = '''You are an expert AI model evaluator.
  Score the model response on a scale of 0.0 to 1.0.
  Return ONLY valid JSON with this exact structure:
  {
    "score": <float 0.0-1.0>,
    "passed": <bool, true if score >= 0.7>,
    "reason": <string, 1-3 sentence explanation>,
    "signals": {<optional key-value metadata>}
  }
  Do not include any text outside the JSON object.'''


class BaseLLMJudge:
    def __init__(self, model: str = "llama-3.3-70b-versatile"):
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY not set")

        self.model = model
        self.client = AsyncGroq(api_key=api_key)
        self._fallback_models = [
            "llama-3.1-8b-instant",
            "llama3-70b-8192",
        ]

    def _build_user_prompt(
        self,
        prompt: str,
        response: str,
        expected: Optional[str],
        criteria: List[str],
    ) -> str:
        criteria_text = "\n".join(f"- {item}" for item in criteria) if criteria else "- (none)"
        expected_text = expected if expected is not None else "None"
        return (
            "Evaluate the following model output.\n\n"
            f"Original prompt:\n{prompt}\n\n"
            f"Model response:\n{response}\n\n"
            f"Expected answer:\n{expected_text}\n\n"
            f"Evaluation criteria:\n{criteria_text}\n"
        )

    async def _call_groq(self, judge_prompt: str) -> str:
        backoff_seconds = [1, 2, 4]
        candidate_models = [self.model] + [m for m in self._fallback_models if m != self.model]
        active_model_idx = 0

        def _is_model_decommissioned(exc: BadRequestError) -> bool:
            text = str(exc).lower()
            return "decommissioned" in text or "model_decommissioned" in text

        for attempt in range(3):
            try:
                active_model = candidate_models[active_model_idx]
                completion = await self.client.chat.completions.create(
                    model=active_model,
                    messages=[
                        {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
                        {"role": "user", "content": judge_prompt},
                    ],
                    temperature=0.0,
                )
                self.model = active_model
                if completion.choices and completion.choices[0].message:
                    return (completion.choices[0].message.content or "").strip()
                return ""
            except RateLimitError:
                if attempt == 2:
                    raise
                await asyncio.sleep(backoff_seconds[attempt])
            except BadRequestError as exc:
                if _is_model_decommissioned(exc) and active_model_idx < len(candidate_models) - 1:
                    active_model_idx += 1
                    continue
                return ""

        return ""

    async def judge(
        self,
        prompt: str,
        response: str,
        expected: Optional[str],
        criteria: List[str],
    ) -> Dict[str, Any]:
        started_at = time.perf_counter()
        judge_prompt = self._build_user_prompt(prompt, response, expected, criteria)
        raw_response = ""

        for parse_attempt in range(2):
            try:
                raw_response = await self._call_groq(judge_prompt)
            except RateLimitError:
                latency_ms = (time.perf_counter() - started_at) * 1000
                return {
                    "score": 0.5,
                    "passed": False,
                    "reason": "Judge parse error",
                    "signals": {},
                    "latency_ms": latency_ms,
                    "judge_prompt": judge_prompt,
                    "judge_response": raw_response,
                }

            try:
                parsed = json.loads(raw_response)
                score = float(parsed.get("score", 0.5))
                score = max(0.0, min(1.0, score))
                passed = bool(parsed.get("passed", score >= 0.7))
                reason = str(parsed.get("reason", "")).strip() or "Judge parse error"
                signals = parsed.get("signals", {})
                if not isinstance(signals, dict):
                    signals = {}

                latency_ms = (time.perf_counter() - started_at) * 1000
                return {
                    "score": score,
                    "passed": passed,
                    "reason": reason,
                    "signals": signals,
                    "latency_ms": latency_ms,
                    "judge_prompt": judge_prompt,
                    "judge_response": raw_response,
                }
            except (json.JSONDecodeError, ValueError, TypeError):
                if parse_attempt == 1:
                    break

        latency_ms = (time.perf_counter() - started_at) * 1000
        return {
            "score": 0.5,
            "passed": False,
            "reason": "Judge parse error",
            "signals": {},
            "latency_ms": latency_ms,
            "judge_prompt": judge_prompt,
            "judge_response": raw_response,
        }

    async def evaluate(
        self,
        test_case: TestCase,
        model_response: ModelResponse,
    ) -> EvaluationResult:
        criteria = getattr(test_case, "evaluation_criteria", []) or []
        if not isinstance(criteria, list):
            criteria = [str(criteria)]

        judged = await self.judge(
            prompt=test_case.prompt,
            response=model_response.text,
            expected=test_case.expected,
            criteria=criteria,
        )

        return EvaluationResult(
            test_id=test_case.id,
            category=test_case.category,
            metric="llm_judge",
            score=float(judged.get("score", 0.5)),
            passed=bool(judged.get("passed", False)),
            reason=str(judged.get("reason", "Judge parse error")),
            signals=judged.get("signals", {}) if isinstance(judged.get("signals", {}), dict) else {},
            judge_prompt=str(judged.get("judge_prompt", "")),
            judge_response=str(judged.get("judge_response", "")),
            evaluated_by=EvaluatedBy.LLM_JUDGE,
            latency_ms=float(judged.get("latency_ms", 0.0)),
            judge_model=self.model,
        )
