# app/evaluator/registry.py

class EvaluatorRegistry:
    def __init__(self):
        self._evaluators = {}

    def register(self, evaluator):
        # Try category first, then supported_categories
        category = getattr(evaluator, "category", None)
        if category:
            # Single category case
            self._evaluators[category] = evaluator
        else:
            supported_categories = getattr(evaluator, "supported_categories", None)
            if supported_categories and len(supported_categories) > 0:
                # Register all supported categories to the same evaluator
                for cat in supported_categories:
                    self._evaluators[cat] = evaluator
            else:
                raise ValueError("Evaluator must define a 'category' or 'supported_categories'")

    def get(self, category: str):
        if category not in self._evaluators:
            raise ValueError(
                f"No evaluator registered for test category: '{category}'"
            )
        return self._evaluators[category]