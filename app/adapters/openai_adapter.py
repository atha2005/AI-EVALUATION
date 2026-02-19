import time
from app.adapters.base import BaseModelAdapter, ModelResponse

class OpenAIAdapter(BaseModelAdapter):
    async def generate(self, prompt: str, params: dict):
        start = time.time()
        response_text = f"Mock answer: Capital of India is New Delhi."
        latency = time.time() - start
        tokens = len(response_text.split())
        return ModelResponse(response_text, latency, tokens)
