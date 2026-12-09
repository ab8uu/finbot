from __future__ import annotations

import base64
import binascii
from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, PositiveFloat, PositiveInt, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_PREFIX = "FINBOT_"
DEFAULT_PROBE_TIMEOUT_SECONDS = 2.0
MIN_JWT_SECRET_BYTES = 32
MIN_BCRYPT_ROUNDS = 4
MAX_BCRYPT_ROUNDS = 16
DOCUMENT_MASTER_KEY_BYTES = 32
DEFAULT_GLINER_MODEL = "ab8u/gliner-finbot-pii"
DEFAULT_GLINER_REVISION = (
    "f22e62c9cd8b387a32d9784fbad0d6e4b389c241"  # pragma: allowlist secret - a commit id
)
MIN_IDENTIFIER_KEY_BYTES = 32
DEFAULT_KNOWLEDGE_BASE_CORPUS = Path("corpus/income_tax_ordinance_2001.json")
DEFAULT_GEMINI_MODELS = ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite")
DEFAULT_LLM_RECORDINGS = Path("tests/fixtures/llm/recordings.json")


class LlmProvider(StrEnum):
    GEMINI = "gemini"
    ANTHROPIC = "anthropic"
    VLLM = "vllm"
    RECORDED = "recorded"


class Environment(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class LogLevel(StrEnum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX,
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    environment: Environment = Environment.DEVELOPMENT
    worker_metrics_port: int = Field(default=9100, ge=0, le=65535)
    log_level: LogLevel = LogLevel.INFO

    database_url: SecretStr = Field(
        description="SQLAlchemy async URL, e.g. postgresql+asyncpg://user:pass@host:5432/finbot",
    )
    db_pool_size: PositiveInt = 10
    db_pool_max_overflow: int = Field(default=10, ge=0)
    redis_url: str = "redis://localhost:6379/0"
    qdrant_url: str = "http://localhost:6333"
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: SecretStr

    cors_allowed_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    health_probe_timeout_seconds: PositiveFloat = DEFAULT_PROBE_TIMEOUT_SECONDS

    jwt_secret: SecretStr = Field(description="HS256 signing key, at least 32 bytes")
    access_token_ttl_minutes: PositiveInt = 15
    refresh_token_ttl_days: PositiveInt = 7
    refresh_cookie_secure: bool = True

    password_hash_rounds: int = Field(default=12, ge=MIN_BCRYPT_ROUNDS, le=MAX_BCRYPT_ROUNDS)
    lockout_max_failures: PositiveInt = 5
    lockout_minutes: PositiveInt = 15
    auth_rate_limit_attempts: PositiveInt = 20
    auth_rate_limit_window_seconds: PositiveInt = 600
    password_breach_check: bool = True
    recaptcha_secret_key: SecretStr | None = None

    frontend_base_url: str = "http://localhost:5173"
    email_verification_ttl_hours: PositiveInt = 24
    password_reset_ttl_minutes: PositiveInt = 30
    smtp_host: str = "localhost"
    smtp_port: PositiveInt = 1025
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_use_starttls: bool = False
    smtp_from_address: str = "no-reply@example.com"
    smtp_from_name: str = "FinBot"

    document_master_key: SecretStr = Field(description="base64url of 32 random bytes")
    identifier_hmac_key: SecretStr = Field(description="at least 32 bytes")
    blob_storage_path: Path = Path("var/blobs")
    extraction_confidence_threshold: float = Field(default=0.85, ge=0.0, le=1.0)
    gliner_model: str = DEFAULT_GLINER_MODEL
    gliner_revision: str | None = DEFAULT_GLINER_REVISION

    llm_provider: LlmProvider = LlmProvider.GEMINI
    gemini_api_key: SecretStr | None = None
    gemini_models: list[str] = Field(default_factory=lambda: list(DEFAULT_GEMINI_MODELS))
    gemini_requests_per_minute: PositiveInt = 15
    gemini_hedge_after_seconds: PositiveFloat | None = 8.0
    vllm_base_url: str = "http://localhost:8001/v1"
    vllm_model: str = "Qwen/Qwen3-8B-Instruct"
    llm_recordings_path: Path = DEFAULT_LLM_RECORDINGS
    llm_record: bool = False
    llm_record_provider: LlmProvider = LlmProvider.GEMINI
    anthropic_api_key: SecretStr | None = None
    anthropic_model: str = "claude-sonnet-5-5"
    anthropic_base_url: str = "https://api.anthropic.com"
    anthropic_effort: Literal["low", "medium", "high", "xhigh", "max"] = "high"
    llm_budget_usd: PositiveFloat = 18.0
    llm_spend_ledger: Path = Path("var/llm-spend.json")
    llm_spend_purpose: str = "app"
    admin_email: str | None = None
    tax_question_rate_limit_attempts: PositiveInt = 30
    tax_question_rate_limit_window_seconds: PositiveInt = 3600

    @field_validator("document_master_key")
    @classmethod
    def _master_key_is_32_bytes(cls, value: SecretStr) -> SecretStr:
        _decode_master_key(value)
        return value

    @field_validator("identifier_hmac_key")
    @classmethod
    def _identifier_key_is_long_enough(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value().encode("utf-8")) < MIN_IDENTIFIER_KEY_BYTES:
            raise ValueError(f"must be at least {MIN_IDENTIFIER_KEY_BYTES} bytes")
        return value

    @property
    def document_master_key_bytes(self) -> bytes:
        return _decode_master_key(self.document_master_key)

    @field_validator("jwt_secret")
    @classmethod
    def _jwt_secret_is_long_enough(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value().encode("utf-8")) < MIN_JWT_SECRET_BYTES:
            raise ValueError(f"must be at least {MIN_JWT_SECRET_BYTES} bytes")
        return value

    @model_validator(mode="after")
    def _production_is_safe(self) -> Settings:
        if self.environment is Environment.PRODUCTION:
            problems = production_problems(self)
            if problems:
                raise ValueError("unsafe for production: " + "; ".join(problems))
        return self

    @property
    def renders_json_logs(self) -> bool:
        return self.environment is not Environment.DEVELOPMENT


_PLACEHOLDER = "change-me"
_LOCAL_HOSTS = ("localhost", "127.0.0.1", "mailhog")


def production_problems(settings: Settings) -> list[str]:
    problems: list[str] = []
    secrets = {
        "jwt_secret": settings.jwt_secret,
        "document_master_key": settings.document_master_key,
        "identifier_hmac_key": settings.identifier_hmac_key,
        "neo4j_password": settings.neo4j_password,
        "database_url": settings.database_url,
    }
    problems += [
        f"{name} is still the example value"
        for name, value in secrets.items()
        if _PLACEHOLDER in value.get_secret_value()
    ]
    if not settings.refresh_cookie_secure:
        problems.append("refresh_cookie_secure must be true (cookies only over HTTPS)")
    if not settings.frontend_base_url.startswith("https://") or any(
        host in settings.frontend_base_url for host in _LOCAL_HOSTS
    ):
        problems.append("frontend_base_url must be the public https:// address")
    if any(not origin.startswith("https://") for origin in settings.cors_allowed_origins):
        problems.append("cors_allowed_origins must all be https://")
    if settings.smtp_host in _LOCAL_HOSTS:
        problems.append("smtp_host must be a real mail server, or no email reaches users")
    if settings.llm_provider is LlmProvider.RECORDED:
        problems.append("llm_provider 'recorded' only replays test replies")
    keys = {
        LlmProvider.ANTHROPIC: settings.anthropic_api_key,
        LlmProvider.GEMINI: settings.gemini_api_key,
    }
    if settings.llm_provider in keys and keys[settings.llm_provider] is None:
        problems.append(f"llm_provider '{settings.llm_provider}' needs its API key")
    return problems


def _decode_master_key(value: SecretStr) -> bytes:
    try:
        key = base64.urlsafe_b64decode(value.get_secret_value().encode("ascii"))
    except (binascii.Error, UnicodeEncodeError) as error:
        raise ValueError("must be base64url") from error
    if len(key) != DOCUMENT_MASTER_KEY_BYTES:
        raise ValueError(f"must decode to {DOCUMENT_MASTER_KEY_BYTES} bytes")
    return key


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX, env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    database_url: SecretStr


class ModelSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX, env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    gliner_model: str = DEFAULT_GLINER_MODEL
    gliner_revision: str | None = DEFAULT_GLINER_REVISION
    log_level: LogLevel = LogLevel.INFO
    environment: Environment = Environment.DEVELOPMENT


class KnowledgeBaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX, env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    database_url: SecretStr
    qdrant_url: str = "http://localhost:6333"
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: SecretStr
    knowledge_base_corpus: Path = DEFAULT_KNOWLEDGE_BASE_CORPUS
    log_level: LogLevel = LogLevel.INFO
    environment: Environment = Environment.DEVELOPMENT


class AdminSeedSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX, env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    admin_email: str | None = None
    admin_password: SecretStr | None = None
    admin_full_name: str = "Platform Administrator"
    password_hash_rounds: int = Field(default=12, ge=MIN_BCRYPT_ROUNDS, le=MAX_BCRYPT_ROUNDS)


@lru_cache(maxsize=1)
def load_settings() -> Settings:
    return Settings()
