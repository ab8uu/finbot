from __future__ import annotations

import pytest
from pydantic import SecretStr, ValidationError

from finbot.config import Environment, LogLevel, Settings

DATABASE_URL = "postgresql+asyncpg://u:p@db:5432/finbot"


@pytest.fixture(autouse=True)
def _isolated_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("FINBOT_DATABASE_URL", "FINBOT_NEO4J_PASSWORD", "FINBOT_LOG_LEVEL"):
        monkeypatch.delenv(name, raising=False)


def test_settings_missing_database_url_raises_validation_error() -> None:
    with pytest.raises(ValidationError, match="database_url"):
        Settings(_env_file=None, neo4j_password=SecretStr("x"))


def test_settings_missing_neo4j_password_raises_validation_error() -> None:
    with pytest.raises(ValidationError, match="neo4j_password"):
        Settings(_env_file=None, database_url=SecretStr(DATABASE_URL))


def test_settings_prefixed_environment_variables_are_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FINBOT_DATABASE_URL", DATABASE_URL)
    monkeypatch.setenv("FINBOT_NEO4J_PASSWORD", "secret-value")
    monkeypatch.setenv("FINBOT_LOG_LEVEL", "DEBUG")

    settings = Settings(_env_file=None)

    assert settings.log_level is LogLevel.DEBUG


def test_settings_unknown_log_level_raises_validation_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FINBOT_LOG_LEVEL", "LOUD")

    with pytest.raises(ValidationError, match="log_level"):
        Settings(
            _env_file=None,
            database_url=SecretStr(DATABASE_URL),
            neo4j_password=SecretStr("x"),
        )


def test_settings_repr_does_not_reveal_secrets() -> None:
    settings = Settings(
        _env_file=None, database_url=SecretStr(DATABASE_URL), neo4j_password=SecretStr("hunter2")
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
    settings = Settings(
        _env_file=None,
        environment=environment,
        database_url=SecretStr(DATABASE_URL),
        neo4j_password=SecretStr("x"),
    )

    assert settings.renders_json_logs is expected
