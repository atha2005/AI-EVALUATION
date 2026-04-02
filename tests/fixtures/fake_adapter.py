"""Fake adapter for tests.

Drop-in replacement for any real provider adapter. Returns configurable
canned responses without making any network calls.
"""

from __future__ import annotations

from app.adapters.base import BaseAdapter, ModelResponse


class FakeAdapter(BaseAdapter):
    """Minimal test double that implements BaseAdapter.

    Parameters
    ----------
    text:
        The canned response text returned for every prompt.
    latency_ms:
        Simulated latency in milliseconds.
    error:
        If set, ``ModelResponse.error`` is populated and ``text`` is empty,
        simulating a failed call.
    """

    def __init__(
        self,
        text: str = "fake model response",
        latency_ms: float = 5.0,
        error: str | None = None,
    ) -> None:
        self._text = text
        self._latency_ms = latency_ms
        self._error = error
        self.call_count: int = 0
        self.last_prompt: str | None = None

    async def call(
        self,
        prompt: str,
        system_prompt: str | None = None,
        max_tokens: int = 1024,
        temperature: float = 0.7,
    ) -> ModelResponse:
        self.call_count += 1
        self.last_prompt = prompt
        if self._error:
            return ModelResponse(text="", latency_ms=self._latency_ms, error=self._error)
        return ModelResponse(
            text=self._text,
            latency_ms=self._latency_ms,
            input_tokens=len(prompt.split()),
            output_tokens=len(self._text.split()),
        )

    def model_name(self) -> str:
        return "fake-model"
