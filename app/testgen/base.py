class BaseTestGenerator:
    def generate(self, model_profile: dict):
        """
        Override in child class.
        Should return a list of TestCase objects.
        """
        raise NotImplementedError
