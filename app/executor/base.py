from abc import ABC, abstractmethod

class BaseExecutor(ABC):
    @abstractmethod
    async def run(self, model, tests):
        pass
