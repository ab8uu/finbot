"""Typed runtime configuration, read from the environment exactly once.

Only the composition roots (``main.create_app``, the ARQ worker and Alembic)
import this module. Services receive the values they need as constructor
arguments, so a service can never quietly start depending on a setting that a
test did not provide - import-linter enforces that boundary.
"""

from __future__ import annotations

from enum import StrEnum
from functools import lru_cache

from pydantic import Field, PositiveFloat, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_PREFIX = "FINBOT_"
DEFAULT_PROBE_TIMEOUT_SECONDS = 2.0


class Environment(StrEnum):
    """Deployment environment; changes log rendering, never behaviour."""

    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class LogLevel(StrEnum):
    """Accepted log levels, constrained so a typo fails at startup, not silently."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class Settings(BaseSettings):
    """All configuration FinBot reads. Secrets have no defaults on purpose.

    A missing database URL or Neo4j password must stop the process at startup;
    a default would let a misconfigured deployment run against the wrong store.
    """

    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX,
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    environment: Environment = Environment.DEVELOPMENT
    log_level: LogLevel = LogLevel.INFO

    database_url: SecretStr = Field(
        description="SQLAlchemy async URL, e.g. postgresql+asyncpg://user:pass@host:5432/finbot",
    )
    redis_url: str = "redis://localhost:6379/0"
    qdrant_url: str = "http://localhost:6333"
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: SecretStr

    cors_allowed_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    health_probe_timeout_seconds: PositiveFloat = DEFAULT_PROBE_TIMEOUT_SECONDS

    @property
    def renders_json_logs(self) -> bool:
        """Human-readable logs locally, JSON everywhere a machine reads them."""
        return self.environment is not Environment.DEVELOPMENT


@lru_cache(maxsize=1)
def load_settings() -> Settings:
    """Build settings once per process; the environment does not change at runtime."""
    return Settings()  # values come from the environment
