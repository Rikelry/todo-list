"""Testes unitários das configurações da aplicação."""

import pytest
from app.core.config import Settings, get_settings
from pydantic import ValidationError

pytestmark = pytest.mark.unit


def test_settings_carrega_valores_do_ambiente(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("LOG_LEVEL", "debug")
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://usuario:senha@localhost:5432/banco"
    )

    settings = Settings(_env_file=None)

    assert settings.environment == "test"
    assert settings.log_level == "DEBUG"
    assert settings.database_url == (
        "postgresql+psycopg://usuario:senha@localhost:5432/banco"
    )


def test_settings_exige_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_settings_rejeita_url_com_driver_nao_assincrono(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql://usuario:senha@localhost:5432/banco"
    )

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    assert "postgresql+psycopg://" in str(exc_info.value)


def test_settings_rejeita_nivel_de_log_invalido(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://usuario:senha@localhost:5432/banco"
    )
    monkeypatch.setenv("LOG_LEVEL", "VERBOSO")

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    assert "Nível de logging inválido" in str(exc_info.value)


def test_get_settings_retorna_instancia_em_cache(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://usuario:senha@localhost:5432/banco"
    )
    get_settings.cache_clear()

    try:
        primeira = get_settings()
        segunda = get_settings()

        assert primeira is segunda
    finally:
        get_settings.cache_clear()
