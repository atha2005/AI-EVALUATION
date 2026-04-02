from __future__ import annotations

import os
from functools import lru_cache
from typing import Mapping

from pydantic import BaseModel, ConfigDict, Field, model_validator


TRUTHY_VALUES = {"1", "true", "t", "yes", "y", "on"}
FALSY_VALUES = {"0", "false", "f", "no", "n", "off"}


def _normalize_bool(value: object | None, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value

    normalized = str(value).strip().lower()
    if normalized in TRUTHY_VALUES:
        return True
    if normalized in FALSY_VALUES:
        return False
    return default


def _normalize_int(value: object | None, default: int) -> int:
    if value is None or str(value).strip() == "":
        return default
    return int(value)


def _normalize_csv(value: object | None) -> list[str]:
    if value is None:
        return []
    return [item.strip() for item in str(value).split(",") if item.strip()]


def _merge_runtime_env() -> dict[str, str]:
    merged: dict[str, str] = {}

    try:
        from dotenv import dotenv_values
    except ImportError:
        dotenv_values = None

    if dotenv_values is not None:
        for key, value in dotenv_values(".env").items():
            if key and value is not None:
                merged[str(key)] = str(value)

    for key, value in os.environ.items():
        merged[key] = value

    return merged


class _SettingsBase(BaseModel):
    model_config = ConfigDict(extra="ignore")


class DatabaseSettings(_SettingsBase):
    enabled: bool = False
    url: str | None = None
    echo: bool = False
    pool_size: int = 10
    max_overflow: int = 20
    pool_pre_ping: bool = True
    pool_timeout_seconds: int = 30
    statement_timeout_ms: int = 30000
    default_schema: str = "public"

    @model_validator(mode="after")
    def validate_enabled_database(self) -> "DatabaseSettings":
        if self.enabled and not self.url:
            raise ValueError("DATABASE_URL is required when DATABASE_ENABLED=true")
        return self


class RedisSettings(_SettingsBase):
    enabled: bool = False
    url: str | None = None
    max_connections: int = 50
    default_ttl_seconds: int = 300
    progress_channel: str = "phase3:progress"
    stream_maxlen: int = 5000

    @model_validator(mode="after")
    def validate_enabled_redis(self) -> "RedisSettings":
        if self.enabled and not self.url:
            raise ValueError("REDIS_URL is required when REDIS_ENABLED=true")
        return self


class CelerySettings(_SettingsBase):
    enabled: bool = False
    broker_url: str | None = None
    result_backend: str | None = None
    task_always_eager: bool = False
    task_serializer: str = "json"
    result_serializer: str = "json"
    accept_content: list[str] = Field(default_factory=lambda: ["json"])
    worker_concurrency: int = 2
    task_soft_time_limit_seconds: int = 300
    task_time_limit_seconds: int = 360
    queue_name: str = "phase3-evaluations"
    beat_enabled: bool = False

    @model_validator(mode="after")
    def validate_enabled_celery(self) -> "CelerySettings":
        if self.enabled and not self.broker_url:
            raise ValueError(
                "CELERY_BROKER_URL is required when CELERY_ENABLED=true and no REDIS_URL fallback is available"
            )
        if self.enabled and not self.result_backend:
            raise ValueError(
                "CELERY_RESULT_BACKEND is required when CELERY_ENABLED=true and no REDIS_URL fallback is available"
            )
        return self


class ClerkSettings(_SettingsBase):
    enabled: bool = False
    secret_key: str | None = None
    publishable_key: str | None = None
    webhook_signing_secret: str | None = None
    frontend_api_url: str | None = None
    jwt_audience: str = "phase3-dashboard"

    @model_validator(mode="after")
    def validate_enabled_clerk(self) -> "ClerkSettings":
        missing: list[str] = []
        if self.enabled:
            if not self.secret_key:
                missing.append("CLERK_SECRET_KEY")
            if not self.publishable_key:
                missing.append("CLERK_PUBLISHABLE_KEY")
            if not self.webhook_signing_secret:
                missing.append("CLERK_WEBHOOK_SIGNING_SECRET")
            if not self.frontend_api_url:
                missing.append("CLERK_FRONTEND_API_URL")
        if missing:
            raise ValueError(
                f"{', '.join(missing)} are required when CLERK_ENABLED=true"
            )
        return self


class StripeSettings(_SettingsBase):
    enabled: bool = False
    secret_key: str | None = None
    webhook_secret: str | None = None
    starter_price_id: str | None = None
    pro_price_id: str | None = None
    portal_return_url: str = "http://localhost:3000/settings/billing"

    @model_validator(mode="after")
    def validate_enabled_stripe(self) -> "StripeSettings":
        missing: list[str] = []
        if self.enabled:
            if not self.secret_key:
                missing.append("STRIPE_SECRET_KEY")
            if not self.webhook_secret:
                missing.append("STRIPE_WEBHOOK_SECRET")
        if missing:
            raise ValueError(
                f"{', '.join(missing)} are required when STRIPE_ENABLED=true"
            )
        return self


class RailwaySettings(_SettingsBase):
    enabled: bool = False
    environment: str = "local"
    service_name: str = "api"
    public_domain: str | None = None
    healthcheck_path: str = "/api/v1/health"


class PgVectorSettings(_SettingsBase):
    enabled: bool = False
    embedding_dimension: int = 1536
    distance_metric: str = "cosine"
    ivfflat_lists: int = 100

    @model_validator(mode="after")
    def validate_embedding_dimension(self) -> "PgVectorSettings":
        if self.embedding_dimension <= 0:
            raise ValueError("PGVECTOR_EMBEDDING_DIMENSION must be greater than 0")
        return self


class MonitoringSettings(_SettingsBase):
    enabled: bool = False
    log_level: str = "INFO"
    service_name: str = "ai-evaluation-platform"
    sentry_dsn: str | None = None
    prometheus_enabled: bool = False
    prometheus_port: int = 9000
    grafana_enabled: bool = False
    otlp_endpoint: str | None = None
    metrics_path: str = "/metrics"


class WebSocketSettings(_SettingsBase):
    enabled: bool = False
    heartbeat_interval_seconds: int = 15
    allowed_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )


class Settings(_SettingsBase):
    APP_NAME: str = "Adaptive AI Evaluation Framework"
    APP_ENV: str = "development"
    DEBUG: bool = True

    OPENAI_API_KEY: str | None = None
    ANTHROPIC_API_KEY: str | None = None
    GROQ_API_KEY: str | None = None
    GEMINI_API_KEY: str | None = None
    HUGGINGFACE_API_KEY: str | None = None
    MODEL_CALL_CONCURRENCY: int = 8
    GEMINI_EMBEDDING_MODELS: list[str] = Field(default_factory=list)

    FRONTEND_APP_URL: str = "http://localhost:3000"
    FRONTEND_API_BASE_URL: str = "http://localhost:8000/api/v1"
    FRONTEND_WS_BASE_URL: str = "ws://localhost:8000/api/v1/ws"

    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    celery: CelerySettings = Field(default_factory=CelerySettings)
    clerk: ClerkSettings = Field(default_factory=ClerkSettings)
    stripe: StripeSettings = Field(default_factory=StripeSettings)
    railway: RailwaySettings = Field(default_factory=RailwaySettings)
    pgvector: PgVectorSettings = Field(default_factory=PgVectorSettings)
    monitoring: MonitoringSettings = Field(default_factory=MonitoringSettings)
    websocket: WebSocketSettings = Field(default_factory=WebSocketSettings)

    @model_validator(mode="after")
    def validate_cross_dependencies(self) -> "Settings":
        if self.pgvector.enabled and not self.database.enabled:
            raise ValueError("DATABASE_ENABLED must be true when PGVECTOR_ENABLED=true")
        if self.websocket.enabled and not self.FRONTEND_WS_BASE_URL:
            raise ValueError("FRONTEND_WS_BASE_URL is required when WEBSOCKET_ENABLED=true")
        return self

    @classmethod
    def from_env(cls, env: Mapping[str, object] | None = None) -> "Settings":
        runtime_env = _merge_runtime_env() if env is None else {key: str(value) for key, value in env.items() if value is not None}
        redis_url = runtime_env.get("REDIS_URL")
        celery_broker_url = runtime_env.get("CELERY_BROKER_URL") or redis_url
        celery_result_backend = runtime_env.get("CELERY_RESULT_BACKEND") or redis_url

        return cls(
            APP_NAME=runtime_env.get("APP_NAME", cls.model_fields["APP_NAME"].default),
            APP_ENV=runtime_env.get("APP_ENV", cls.model_fields["APP_ENV"].default),
            DEBUG=_normalize_bool(
                runtime_env.get("DEBUG"), cls.model_fields["DEBUG"].default
            ),
            OPENAI_API_KEY=runtime_env.get("OPENAI_API_KEY"),
            ANTHROPIC_API_KEY=runtime_env.get("ANTHROPIC_API_KEY"),
            GROQ_API_KEY=runtime_env.get("GROQ_API_KEY"),
            GEMINI_API_KEY=runtime_env.get("GEMINI_API_KEY"),
            HUGGINGFACE_API_KEY=runtime_env.get("HUGGINGFACE_API_KEY"),
            MODEL_CALL_CONCURRENCY=_normalize_int(
                runtime_env.get("MODEL_CALL_CONCURRENCY"),
                cls.model_fields["MODEL_CALL_CONCURRENCY"].default,
            ),
            GEMINI_EMBEDDING_MODELS=_normalize_csv(
                runtime_env.get("GEMINI_EMBEDDING_MODELS")
            ),
            FRONTEND_APP_URL=runtime_env.get(
                "FRONTEND_APP_URL",
                cls.model_fields["FRONTEND_APP_URL"].default,
            ),
            FRONTEND_API_BASE_URL=runtime_env.get(
                "FRONTEND_API_BASE_URL",
                cls.model_fields["FRONTEND_API_BASE_URL"].default,
            ),
            FRONTEND_WS_BASE_URL=runtime_env.get(
                "FRONTEND_WS_BASE_URL",
                cls.model_fields["FRONTEND_WS_BASE_URL"].default,
            ),
            database=DatabaseSettings(
                enabled=_normalize_bool(runtime_env.get("DATABASE_ENABLED")),
                url=runtime_env.get("DATABASE_URL"),
                echo=_normalize_bool(runtime_env.get("DATABASE_ECHO")),
                pool_size=_normalize_int(runtime_env.get("DATABASE_POOL_SIZE"), 10),
                max_overflow=_normalize_int(runtime_env.get("DATABASE_MAX_OVERFLOW"), 20),
                pool_pre_ping=_normalize_bool(
                    runtime_env.get("DATABASE_POOL_PRE_PING"), True
                ),
                pool_timeout_seconds=_normalize_int(
                    runtime_env.get("DATABASE_POOL_TIMEOUT_SECONDS"), 30
                ),
                statement_timeout_ms=_normalize_int(
                    runtime_env.get("DATABASE_STATEMENT_TIMEOUT_MS"), 30000
                ),
                default_schema=runtime_env.get("DATABASE_SCHEMA", "public"),
            ),
            redis=RedisSettings(
                enabled=_normalize_bool(runtime_env.get("REDIS_ENABLED")),
                url=redis_url,
                max_connections=_normalize_int(
                    runtime_env.get("REDIS_MAX_CONNECTIONS"), 50
                ),
                default_ttl_seconds=_normalize_int(
                    runtime_env.get("REDIS_DEFAULT_TTL_SECONDS"), 300
                ),
                progress_channel=runtime_env.get(
                    "REDIS_PROGRESS_CHANNEL", "phase3:progress"
                ),
                stream_maxlen=_normalize_int(
                    runtime_env.get("REDIS_STREAM_MAXLEN"), 5000
                ),
            ),
            celery=CelerySettings(
                enabled=_normalize_bool(runtime_env.get("CELERY_ENABLED")),
                broker_url=celery_broker_url,
                result_backend=celery_result_backend,
                task_always_eager=_normalize_bool(
                    runtime_env.get("CELERY_TASK_ALWAYS_EAGER")
                ),
                task_serializer=runtime_env.get("CELERY_TASK_SERIALIZER", "json"),
                result_serializer=runtime_env.get("CELERY_RESULT_SERIALIZER", "json"),
                accept_content=_normalize_csv(
                    runtime_env.get("CELERY_ACCEPT_CONTENT")
                )
                or ["json"],
                worker_concurrency=_normalize_int(
                    runtime_env.get("CELERY_WORKER_CONCURRENCY"), 2
                ),
                task_soft_time_limit_seconds=_normalize_int(
                    runtime_env.get("CELERY_TASK_SOFT_TIME_LIMIT_SECONDS"), 300
                ),
                task_time_limit_seconds=_normalize_int(
                    runtime_env.get("CELERY_TASK_TIME_LIMIT_SECONDS"), 360
                ),
                queue_name=runtime_env.get(
                    "CELERY_QUEUE_NAME", "phase3-evaluations"
                ),
                beat_enabled=_normalize_bool(runtime_env.get("CELERY_BEAT_ENABLED")),
            ),
            clerk=ClerkSettings(
                enabled=_normalize_bool(runtime_env.get("CLERK_ENABLED")),
                secret_key=runtime_env.get("CLERK_SECRET_KEY"),
                publishable_key=runtime_env.get("CLERK_PUBLISHABLE_KEY"),
                webhook_signing_secret=runtime_env.get(
                    "CLERK_WEBHOOK_SIGNING_SECRET"
                ),
                frontend_api_url=runtime_env.get("CLERK_FRONTEND_API_URL"),
                jwt_audience=runtime_env.get(
                    "CLERK_JWT_AUDIENCE", "phase3-dashboard"
                ),
            ),
            stripe=StripeSettings(
                enabled=_normalize_bool(runtime_env.get("STRIPE_ENABLED")),
                secret_key=runtime_env.get("STRIPE_SECRET_KEY"),
                webhook_secret=runtime_env.get("STRIPE_WEBHOOK_SECRET"),
                starter_price_id=runtime_env.get("STRIPE_STARTER_PRICE_ID"),
                pro_price_id=runtime_env.get("STRIPE_PRO_PRICE_ID"),
                portal_return_url=runtime_env.get(
                    "STRIPE_PORTAL_RETURN_URL",
                    "http://localhost:3000/settings/billing",
                ),
            ),
            railway=RailwaySettings(
                enabled=_normalize_bool(runtime_env.get("RAILWAY_ENABLED")),
                environment=runtime_env.get("RAILWAY_ENVIRONMENT", "local"),
                service_name=runtime_env.get("RAILWAY_SERVICE_NAME", "api"),
                public_domain=runtime_env.get("RAILWAY_PUBLIC_DOMAIN"),
                healthcheck_path=runtime_env.get(
                    "RAILWAY_HEALTHCHECK_PATH", "/api/v1/health"
                ),
            ),
            pgvector=PgVectorSettings(
                enabled=_normalize_bool(runtime_env.get("PGVECTOR_ENABLED")),
                embedding_dimension=_normalize_int(
                    runtime_env.get("PGVECTOR_EMBEDDING_DIMENSION"), 1536
                ),
                distance_metric=runtime_env.get("PGVECTOR_DISTANCE_METRIC", "cosine"),
                ivfflat_lists=_normalize_int(
                    runtime_env.get("PGVECTOR_IVFFLAT_LISTS"), 100
                ),
            ),
            monitoring=MonitoringSettings(
                enabled=_normalize_bool(runtime_env.get("MONITORING_ENABLED")),
                log_level=runtime_env.get("LOG_LEVEL", "INFO"),
                service_name=runtime_env.get(
                    "MONITORING_SERVICE_NAME", "ai-evaluation-platform"
                ),
                sentry_dsn=runtime_env.get("SENTRY_DSN"),
                prometheus_enabled=_normalize_bool(
                    runtime_env.get("PROMETHEUS_ENABLED")
                ),
                prometheus_port=_normalize_int(
                    runtime_env.get("PROMETHEUS_PORT"), 9000
                ),
                grafana_enabled=_normalize_bool(runtime_env.get("GRAFANA_ENABLED")),
                otlp_endpoint=runtime_env.get("OTEL_EXPORTER_OTLP_ENDPOINT"),
                metrics_path=runtime_env.get("PROMETHEUS_METRICS_PATH", "/metrics"),
            ),
            websocket=WebSocketSettings(
                enabled=_normalize_bool(runtime_env.get("WEBSOCKET_ENABLED")),
                heartbeat_interval_seconds=_normalize_int(
                    runtime_env.get("WEBSOCKET_HEARTBEAT_INTERVAL_SECONDS"), 15
                ),
                allowed_origins=_normalize_csv(
                    runtime_env.get("WEBSOCKET_ALLOWED_ORIGINS")
                )
                or ["http://localhost:3000", "http://127.0.0.1:3000"],
            ),
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings.from_env()


settings = get_settings()
