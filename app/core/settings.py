from pydantic import BaseSettings

class Settings(BaseSettings):
    APP_NAME: str = "Adaptive AI Evaluation Framework"
    DEBUG: bool = True

settings = Settings()
