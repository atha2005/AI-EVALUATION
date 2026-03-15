import asyncio
import time
from typing import Optional

import requests

from app.adapters.base import BaseAdapter, ModelResponse


class AdapterError(Exception):
    pass


class OllamaAdapter(BaseAdapter):
    def __init__(self, base_url: str = "http://localhost:11434", model: str = "llama2"):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._timeout_s = 30

    def _post_generate(self, prompt: str, system_prompt: str) -> requests.Response:
        return requests.post(
            f"{self.base_url}/api/generate",
            json={
                "model": self.model,
                "prompt": prompt,
                "system": system_prompt,
                "stream": False,
            },
            timeout=self._timeout_s,
        )

    async def generate(self, prompt: str, system_prompt: str = "") -> ModelResponse:
        started_at = time.time()
        try:
            response = await asyncio.to_thread(
                self._post_generate,
                prompt,
                system_prompt,
            )
        except requests.exceptions.ConnectionError as exc:
            raise AdapterError(f"Ollama not reachable at {self.base_url}") from exc
        except requests.exceptions.RequestException as exc:
            return ModelResponse(
                text="",
                latency_ms=(time.time() - started_at) * 1000.0,
                error=str(exc),
            )

        latency_ms = (time.time() - started_at) * 1000.0
        if response.status_code >= 400:
            return ModelResponse(
                text="",
                latency_ms=latency_ms,
                error=f"Ollama error {response.status_code}: {response.text[:200]}",
            )

        try:
            payload = response.json()
        except ValueError:
            return ModelResponse(
                text="",
                latency_ms=latency_ms,
                error="Invalid JSON response from Ollama",
            )

        text = str(payload.get("response", "")).strip()
        model_response = ModelResponse(
            text=text,
            latency_ms=latency_ms,
            input_tokens=0,
            output_tokens=0,
            cost_usd=0.0,
            finish_reason="stop",
            error=None,
        )
        setattr(model_response, "model_name", self.model)
        return model_response

    async def call(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 1024,
        temperature: float = 0.7,
    ) -> ModelResponse:
        _ = max_tokens
        _ = temperature
        return await self.generate(prompt, system_prompt or "")

    def model_name(self) -> str:
        return self.model

