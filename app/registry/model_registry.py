# Copyright 2024 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import json
import os
from typing import Dict, Optional

from app.core.schemas import ModelRecord

class ModelRegistry:
    def __init__(self, registry_path: str):
        self.registry_path = registry_path
        self.models: Dict[str, ModelRecord] = {}
        self._load_models()

    def _load_models(self):
        if os.path.exists(self.registry_path):
            with open(self.registry_path, "r") as f:
                data = json.load(f)
                for model_data in data.get("models", []):
                    model = ModelRecord(**model_data)
                    self.models[model.name] = model

    def _save_models(self):
        with open(self.registry_path, "w") as f:
            json.dump({"models": [model.dict() for model in self.models.values()]}, f, indent=2)

    def add_model(self, model: ModelRecord):
        if model.name in self.models:
            raise ValueError(f"Model with name '{model.name}' already exists.")
        self.models[model.name] = model
        self._save_models()

    def get_model(self, name: str) -> Optional[ModelRecord]:
        return self.models.get(name)

    def list_models(self) -> list[ModelRecord]:
        return list(self.models.values())

    def update_model(self, name: str, model: ModelRecord) -> Optional[ModelRecord]:
        if name not in self.models:
            return None
        self.models[name] = model
        self._save_models()
        return model

    def delete_model(self, name: str) -> bool:
        if name in self.models:
            del self.models[name]
            self._save_models()
            return True
        return False
