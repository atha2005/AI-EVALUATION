import asyncio
import time
from typing import Optional

import requests

from app.adapters.base import BaseAdapter, ModelResponse


class AdapterError(Exception):
    pass


class HuggingFaceAdapter(BaseAdapter):
    def __init__(self, model_id: str, api_key: str):
        self.model_id = model_id
        self.api_key = api_key
        self.url = f"https://api-inference.huggingface.co/models/{model_id}"
        self._timeout_s = 30

    def _post_generate(self, payload: dict) -> requests.Response:
        return requests.post(
            self.url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=self._timeout_s,
        )

    @staticmethod
    def _extract_text(body) -> str:
        if isinstance(body, list) and body:
            first = body[0]
            if isinstance(first, dict):
                return str(first.get("generated_text", "")).strip()
        if isinstance(body, dict):
            if "generated_text" in body:
                return str(body.get("generated_text", "")).strip()
            if "choices" in body and isinstance(body["choices"], list) and body["choices"]:
                first_choice = body["choices"][0]
                if isinstance(first_choice, dict):
                    message = first_choice.get("message", {})
                    if isinstance(message, dict):
                        return str(message.get("content", "")).strip()
                    return str(first_choice.get("text", "")).strip()
        return ""

    async def generate(self, prompt: str, system_prompt: str = "") -> ModelResponse:
        started_at = time.time()
        final_prompt = prompt if not system_prompt else f"{system_prompt}\n\n{prompt}"
        payload = {"inputs": final_prompt}

        for attempt in range(2):
            try:
                response = await asyncio.to_thread(self._post_generate, payload)
            except requests.exceptions.RequestException as exc:
                return ModelResponse(
                    text="",
                    latency_ms=(time.time() - started_at) * 1000.0,
                    error=str(exc),
                )

            body = None
            try:
                body = response.json()
            except ValueError:
                body = None

            if response.status_code == 503:
                body_text = ""
                if isinstance(body, dict):
                    body_text = str(body.get("error", ""))
                if "loading" in body_text.lower() and attempt == 0:
                    await asyncio.sleep(20)
                    continue

            if response.status_code >= 400:
                return ModelResponse(
                    text="",
                    latency_ms=(time.time() - started_at) * 1000.0,
                    error=f"HuggingFace error {response.status_code}: {response.text[:200]}",
                )

            text = self._extract_text(body)
            model_response = ModelResponse(
                text=text,
                latency_ms=(time.time() - started_at) * 1000.0,
                input_tokens=0,
                output_tokens=0,
                cost_usd=0.0,
                finish_reason="stop",
                error=None,
            )
            setattr(model_response, "model_name", self.model_id)
            return model_response

        return ModelResponse(
            text="",
            latency_ms=(time.time() - started_at) * 1000.0,
            error="HuggingFace model is still loading",
        )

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
        return self.model_id

