from __future__ import annotations

import unittest

from pydantic import ValidationError

from app.core.settings import Settings


class SettingsContractTests(unittest.TestCase):
    def test_defaults_preserve_phase2_boot(self) -> None:
        settings = Settings.from_env({})

        self.assertEqual(settings.APP_NAME, "Adaptive AI Evaluation Framework")
        self.assertEqual(settings.APP_ENV, "development")
        self.assertTrue(settings.DEBUG)
        self.assertEqual(settings.MODEL_CALL_CONCURRENCY, 8)
        self.assertEqual(settings.GEMINI_EMBEDDING_MODELS, [])
        self.assertFalse(settings.database.enabled)
        self.assertFalse(settings.redis.enabled)
        self.assertFalse(settings.celery.enabled)
        self.assertFalse(settings.clerk.enabled)
        self.assertFalse(settings.stripe.enabled)
        self.assertEqual(settings.FRONTEND_API_BASE_URL, "http://localhost:8000/api/v1")
        self.assertEqual(settings.FRONTEND_WS_BASE_URL, "ws://localhost:8000/api/v1/ws")

    def test_parses_phase3_sections_and_existing_provider_values(self) -> None:
        settings = Settings.from_env(
            {
                "DEBUG": "false",
                "OPENAI_API_KEY": "openai-key",
                "ANTHROPIC_API_KEY": "anthropic-key",
                "GROQ_API_KEY": "groq-key",
                "GEMINI_API_KEY": "gemini-key",
                "HUGGINGFACE_API_KEY": "hf-key",
                "MODEL_CALL_CONCURRENCY": "16",
                "GEMINI_EMBEDDING_MODELS": "text-embedding-004, models/embedding-001",
                "DATABASE_ENABLED": "true",
                "DATABASE_URL": "postgresql+asyncpg://postgres:postgres@localhost:5432/ai_eval",
                "REDIS_ENABLED": "true",
                "REDIS_URL": "redis://localhost:6379/0",
                "CELERY_ENABLED": "true",
                "CELERY_WORKER_CONCURRENCY": "6",
                "CLERK_ENABLED": "true",
                "CLERK_SECRET_KEY": "sk_test_clerk",
                "CLERK_PUBLISHABLE_KEY": "pk_test_clerk",
                "CLERK_WEBHOOK_SIGNING_SECRET": "whsec_clerk",
                "CLERK_FRONTEND_API_URL": "https://example.clerk.accounts.dev",
                "STRIPE_ENABLED": "true",
                "STRIPE_SECRET_KEY": "sk_test_stripe",
                "STRIPE_WEBHOOK_SECRET": "whsec_stripe",
                "PGVECTOR_ENABLED": "true",
                "MONITORING_ENABLED": "true",
                "PROMETHEUS_ENABLED": "true",
                "PROMETHEUS_PORT": "9100",
                "WEBSOCKET_ENABLED": "true",
                "WEBSOCKET_ALLOWED_ORIGINS": "http://localhost:3000,http://127.0.0.1:3000",
            }
        )

        self.assertFalse(settings.DEBUG)
        self.assertEqual(settings.OPENAI_API_KEY, "openai-key")
        self.assertEqual(settings.ANTHROPIC_API_KEY, "anthropic-key")
        self.assertEqual(settings.GROQ_API_KEY, "groq-key")
        self.assertEqual(settings.GEMINI_API_KEY, "gemini-key")
        self.assertEqual(settings.HUGGINGFACE_API_KEY, "hf-key")
        self.assertEqual(settings.MODEL_CALL_CONCURRENCY, 16)
        self.assertEqual(
            settings.GEMINI_EMBEDDING_MODELS,
            ["text-embedding-004", "models/embedding-001"],
        )
        self.assertTrue(settings.database.enabled)
        self.assertEqual(
            settings.database.url,
            "postgresql+asyncpg://postgres:postgres@localhost:5432/ai_eval",
        )
        self.assertTrue(settings.redis.enabled)
        self.assertEqual(settings.celery.broker_url, "redis://localhost:6379/0")
        self.assertEqual(settings.celery.result_backend, "redis://localhost:6379/0")
        self.assertEqual(settings.celery.worker_concurrency, 6)
        self.assertTrue(settings.clerk.enabled)
        self.assertEqual(settings.clerk.frontend_api_url, "https://example.clerk.accounts.dev")
        self.assertTrue(settings.stripe.enabled)
        self.assertTrue(settings.pgvector.enabled)
        self.assertTrue(settings.monitoring.prometheus_enabled)
        self.assertEqual(settings.monitoring.prometheus_port, 9100)
        self.assertEqual(
            settings.websocket.allowed_origins,
            ["http://localhost:3000", "http://127.0.0.1:3000"],
        )

    def test_database_url_is_required_when_database_is_enabled(self) -> None:
        with self.assertRaises(ValidationError) as error:
            Settings.from_env({"DATABASE_ENABLED": "true"})

        self.assertIn(
            "DATABASE_URL is required when DATABASE_ENABLED=true",
            str(error.exception),
        )

    def test_celery_requires_broker_or_redis_fallback(self) -> None:
        with self.assertRaises(ValidationError) as error:
            Settings.from_env({"CELERY_ENABLED": "true"})

        self.assertIn(
            "CELERY_BROKER_URL is required when CELERY_ENABLED=true and no REDIS_URL fallback is available",
            str(error.exception),
        )

    def test_clerk_and_stripe_enabled_modes_raise_clear_errors(self) -> None:
        with self.assertRaises(ValidationError) as clerk_error:
            Settings.from_env({"CLERK_ENABLED": "true"})

        self.assertIn("CLERK_SECRET_KEY", str(clerk_error.exception))
        self.assertIn("CLERK_PUBLISHABLE_KEY", str(clerk_error.exception))
        self.assertIn("CLERK_WEBHOOK_SIGNING_SECRET", str(clerk_error.exception))
        self.assertIn("CLERK_FRONTEND_API_URL", str(clerk_error.exception))

        with self.assertRaises(ValidationError) as stripe_error:
            Settings.from_env({"STRIPE_ENABLED": "true"})

        self.assertIn("STRIPE_SECRET_KEY", str(stripe_error.exception))
        self.assertIn("STRIPE_WEBHOOK_SECRET", str(stripe_error.exception))


if __name__ == "__main__":
    unittest.main()
