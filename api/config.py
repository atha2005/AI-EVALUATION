import os

from dotenv import load_dotenv


load_dotenv()

_PROVIDER_KEY_MAP = {
    "groq": "GROQ_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "openai": "OPENAI_API_KEY",
    "huggingface": "HUGGINGFACE_API_KEY",
}


def check_available_providers() -> list[str]:
    providers: list[str] = []
    for provider, key_name in _PROVIDER_KEY_MAP.items():
        raw_value = os.getenv(key_name)
        if raw_value and raw_value.strip():
            providers.append(provider)
    return providers