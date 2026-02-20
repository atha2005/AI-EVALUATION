import asyncio
import os
import time
from typing import Optional

from dotenv import load_dotenv
from openai import APIConnectionError, APITimeoutError, AsyncOpenAI, RateLimitError

from app.adapters.base import BaseAdapter, ModelResponse


class AnthropicAdapter(BaseAdapter):
    def __init__(self, model: str = "gemini-2.0-flash-lite"):
        load_dotenv()
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY not set")

        self._model = model
        self._client = AsyncOpenAI(
            api_key=api_key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        )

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
                response = await self._client.chat.completions.create(
                    model=self._model,
                    messages=messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
                latency_ms = (time.time() - started_at) * 1000

                text = ""
                if response.choices and response.choices[0].message:
                    text = response.choices[0].message.content or ""

                input_tokens = response.usage.prompt_tokens if response.usage else 0
                output_tokens = response.usage.completion_tokens if response.usage else 0

                return ModelResponse(
                    text=text,
                    latency_ms=latency_ms,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    cost_usd=0.0,
                    finish_reason=(
                        response.choices[0].finish_reason
                        if response.choices and response.choices[0].finish_reason
                        else "stop"
                    ),
                    error=None,
                )
            except (RateLimitError, APITimeoutError, APIConnectionError) as exc:
                if attempt == 2:
                    return ModelResponse(
                        text="",
                        latency_ms=(time.time() - started_at) * 1000,
                        error=str(exc),
                    )
                await asyncio.sleep(delays[attempt])

    def model_name(self) -> str:
        return self._model
