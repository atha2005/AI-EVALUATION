import asyncio
import os
import time
from typing import Optional

from dotenv import load_dotenv
from openai import (
    APIConnectionError,
    APITimeoutError,
    AsyncOpenAI,
    AuthenticationError,
    BadRequestError,
    RateLimitError,
)

from app.adapters.base import BaseAdapter, ModelResponse


class OpenAIAdapter(BaseAdapter):
    def __init__(self, model: str = "llama-3.3-70b-versatile"):
        load_dotenv()
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY not set")

        self._model = model
        self._client = AsyncOpenAI(
            api_key=api_key,
            base_url="https://api.groq.com/openai/v1",
        )
        self._request_timeout_s = 30.0

    async def call(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 1024,
        temperature: float = 0.7,
    ) -> ModelResponse:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        delays = [1, 2, 4]
        for attempt in range(3):
            started_at = time.time()
            try:
                response = await asyncio.wait_for(
                    self._client.chat.completions.create(
                        model=self._model,
                        messages=messages,
                        max_tokens=max_tokens,
                        temperature=temperature,
                        timeout=self._request_timeout_s,
                    ),
                    timeout=self._request_timeout_s + 1.0,
                )
                latency_ms = (time.time() - started_at) * 1000

                text = ""
                if response.choices and response.choices[0].message:
                    text = response.choices[0].message.content or ""

                input_tokens = response.usage.prompt_tokens if response.usage else 0
                output_tokens = response.usage.completion_tokens if response.usage else 0
                finish_reason = (
                    response.choices[0].finish_reason
                    if response.choices and response.choices[0].finish_reason
                    else "stop"
                )

                # Kept per requested pricing constants.
                input_cost = (input_tokens / 1000) * 0.00015
                output_cost = (output_tokens / 1000) * 0.0006

                return ModelResponse(
                    text=text,
                    latency_ms=latency_ms,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    cost_usd=input_cost + output_cost,
                    finish_reason=finish_reason,
                    error=None,
                )
            except (RateLimitError, APITimeoutError, APIConnectionError, TimeoutError) as exc:
                if attempt == 2:
                    return ModelResponse(
                        text="",
                        latency_ms=(time.time() - started_at) * 1000,
                        error=str(exc),
                    )
                await asyncio.sleep(delays[attempt])
            except (AuthenticationError, BadRequestError) as exc:
                return ModelResponse(
                    text="",
                    latency_ms=(time.time() - started_at) * 1000,
                    error=str(exc),
                )

    def model_name(self) -> str:
        return self._model
