from dataclasses import dataclass
from datetime import datetime

@dataclass
class ModelVersion:
    name: str
    provider: str
    version: str
    parameters: dict
    created_at: str = datetime.utcnow().isoformat()

    def id(self):
        return f"{self.provider}:{self.name}:{self.version}"
