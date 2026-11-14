from __future__ import annotations

import pytest
from pydantic import SecretStr, ValidationError

from finbot.config import Environment, LogLevel, Settings
from tests.conftest import (
    TEST_DOCUMENT_MASTER_KEY,
    TEST_IDENTIFIER_HMAC_KEY,
    make_test_settings,
)

DATABASE_URL = "postgresql+asyncpg://u:p@db:5432/finbot"
JWT_SECRET = "j" * 32
REQUIRED_ENVIRONMENT = (
    "FINBOT_DATABASE_URL",
    "FINBOT_NEO4J_PASSWORD",
    "FINBOT_JWT_SECRET",
    "FINBOT_DOCUMENT_MASTER_KEY",
    "FINBOT_IDENTIFIER_HMAC_KEY",
)


@pytest.fixture(autouse=True)
def _isolated_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (*REQUIRED_ENVIRONMENT, "FINBOT_LOG_LEVEL"):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize(
    "missing",
    ["database_url", "neo4j_password", "jwt_secret", "document_master_key", "identifier_hmac_key"],
)
def test_settings_missing_secret_raises_validation_error(missing: str) -> None:
    values: dict[str, object] = {
        "database_url": SecretStr(DATABASE_URL),
        "neo4j_password": SecretStr("x"),
        "jwt_secret": SecretStr(JWT_SECRET),
        "document_master_key": SecretStr(TEST_DOCUMENT_MASTER_KEY),
        "identifier_hmac_key": SecretStr(TEST_IDENTIFIER_HMAC_KEY),
    }
    del values[missing]

    with pytest.raises(ValidationError, match=missing):
        Settings(_env_file=None, **values)  # type: ignore[arg-type]


def test_settings_short_jwt_secret_is_refused() -> None:
    with pytest.raises(ValidationError, match="at least 32 bytes"):
        make_test_settings(jwt_secret=SecretStr("too-short"))


def test_settings_prefixed_environment_variables_are_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FINBOT_DATABASE_URL", DATABASE_URL)
    monkeypatch.setenv("FINBOT_NEO4J_PASSWORD", "secret-value")
    monkeypatch.setenv("FINBOT_JWT_SECRET", JWT_SECRET)
    monkeypatch.setenv("FINBOT_DOCUMENT_MASTER_KEY", TEST_DOCUMENT_MASTER_KEY)
    monkeypatch.setenv("FINBOT_IDENTIFIER_HMAC_KEY", TEST_IDENTIFIER_HMAC_KEY)
    monkeypatch.setenv("FINBOT_LOG_LEVEL", "DEBUG")

    settings = Settings(_env_file=None)

    assert settings.log_level is LogLevel.DEBUG


def test_settings_unknown_log_level_raises_validation_error() -> None:
    with pytest.raises(ValidationError, match="log_level"):
        make_test_settings(log_level="LOUD")


def test_settings_bcrypt_rounds_below_minimum_are_refused() -> None:
    with pytest.raises(ValidationError, match="password_hash_rounds"):
        make_test_settings(password_hash_rounds=3)


def test_settings_repr_does_not_reveal_secrets() -> None:
    settings = make_test_settings(
        database_url=SecretStr(DATABASE_URL), neo4j_password=SecretStr("hunter2")
    )

    rendered = repr(settings)

    assert "hunter2" not in rendered
    assert "u:p@" not in rendered


@pytest.mark.parametrize(
    ("environment", "expected"),
    [
        (Environment.DEVELOPMENT, False),
        (Environment.TEST, True),
        (Environment.PRODUCTION, True),
    ],
)
def test_renders_json_logs_depends_on_environment(environment: Environment, expected: bool) -> None:
    settings = (
        _production()
        if environment is Environment.PRODUCTION
        else make_test_settings(environment=environment)
    )
    assert settings.renders_json_logs is expected


@pytest.mark.parametrize(
    "master_key",
    ["not base64 at all!", "dG9vLXNob3J0"],  # garbage, and 9 decoded bytes
    ids=["not-base64", "wrong-length"],
)
def test_settings_document_master_key_must_decode_to_32_bytes(master_key: str) -> None:
    with pytest.raises(ValidationError, match="document_master_key"):
        make_test_settings(document_master_key=SecretStr(master_key))


def test_settings_decode_the_master_key() -> None:
    assert make_test_settings().document_master_key_bytes == b"test-only-master-key-of-32-bytes"


def test_settings_short_identifier_key_is_refused() -> None:
    with pytest.raises(ValidationError, match="at least 32 bytes"):
        make_test_settings(identifier_hmac_key=SecretStr("short"))


def test_settings_confidence_threshold_is_a_fraction() -> None:
    with pytest.raises(ValidationError, match="extraction_confidence_threshold"):
        make_test_settings(extraction_confidence_threshold=1.5)


def _production(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "environment": Environment.PRODUCTION,
        "frontend_base_url": "https://finbot.example.pk",
        "cors_allowed_origins": ["https://finbot.example.pk"],
        "smtp_host": "smtp.example.pk",
        "llm_provider": "anthropic",
        "anthropic_api_key": SecretStr("sk-test"),
        "refresh_cookie_secure": True,
    }
    values.update(overrides)
    return make_test_settings(**values)


def test_a_ready_production_configuration_starts() -> None:
    assert _production().environment is Environment.PRODUCTION


@pytest.mark.parametrize(
    ("override", "complaint"),
    [
        ({"refresh_cookie_secure": False}, "refresh_cookie_secure"),
        ({"frontend_base_url": "http://localhost:5173"}, "frontend_base_url"),
        ({"cors_allowed_origins": ["http://localhost:5173"]}, "cors_allowed_origins"),
        ({"smtp_host": "mailhog"}, "smtp_host"),
        ({"llm_provider": "recorded"}, "recorded"),
        ({"anthropic_api_key": None}, "needs its API key"),
        (
            {"jwt_secret": SecretStr("change-me-to-a-random-value-of-at-least-32-bytes")},
            "jwt_secret",
        ),
    ],
)
def test_production_refuses_development_shortcuts(
    override: dict[str, object], complaint: str
) -> None:
    with pytest.raises(ValidationError, match=complaint):
        _production(**override)


def test_development_keeps_its_shortcuts() -> None:
    settings = make_test_settings(refresh_cookie_secure=False, smtp_host="localhost")
    assert settings.environment is not Environment.PRODUCTION
