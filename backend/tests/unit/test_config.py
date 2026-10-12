from __future__ import annotations

import pytest
from pydantic import SecretStr, ValidationError

from finbot.config import Environment, LogLevel, Settings
from tests.conftest import make_test_settings

DATABASE_URL = "postgresql+asyncpg://u:p@db:5432/finbot"
JWT_SECRET = "j" * 32
REQUIRED_ENVIRONMENT = ("FINBOT_DATABASE_URL", "FINBOT_NEO4J_PASSWORD", "FINBOT_JWT_SECRET")


@pytest.fixture(autouse=True)
def _isolated_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (*REQUIRED_ENVIRONMENT, "FINBOT_LOG_LEVEL"):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize("missing", ["database_url", "neo4j_password", "jwt_secret"])
def test_settings_missing_secret_raises_validation_error(missing: str) -> None:
    values: dict[str, object] = {
        "database_url": SecretStr(DATABASE_URL),
        "neo4j_password": SecretStr("x"),
        "jwt_secret": SecretStr(JWT_SECRET),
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
    assert make_test_settings(environment=environment).renders_json_logs is expected
