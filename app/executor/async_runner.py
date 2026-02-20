import asyncio
from app.executor.base import BaseExecutor
from app.adapters.base import BaseModelAdapter
from app.core.schemas import TestCase

class AsyncExecutor(BaseExecutor):
    async def run(self, model: BaseModelAdapter, tests: list[TestCase]):
        tasks = [self._run_single(model, test) for test in tests]
        return await asyncio.gather(*tasks)

    async def _run_single(self, model, test):
        result = await model.generate(test.prompt, {})
        return {
            "test_id": test.id,
            "prompt": test.prompt,
            "response": result.text,
            "latency": result.latency,
            "tokens": result.tokens
        }
