"""Testes unitários das configurações da aplicação."""

import pytest
from app.core.config import ConfiguracaoInicial, Settings, get_settings
from pydantic import SecretStr, ValidationError

pytestmark = pytest.mark.unit

_SECRET_TESTE = "chave-secreta-de-teste-com-mais-de-32-caracteres"


def _definir_ambiente_minimo(monkeypatch) -> None:
    """Define as variáveis obrigatórias para instanciar ``Settings``."""
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://usuario:senha@localhost:5432/banco"
    )
    monkeypatch.setenv("SECRET_KEY", _SECRET_TESTE)
    monkeypatch.delenv("AUTH_RATE_LIMIT_ENABLED", raising=False)


def test_settings_carrega_valores_do_ambiente(monkeypatch):
    _definir_ambiente_minimo(monkeypatch)
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("LOG_LEVEL", "debug")
    monkeypatch.setenv("JWT_ALGORITHM", "hs512")
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15")
    monkeypatch.setenv("REFRESH_TOKEN_EXPIRE_DAYS", "3")

    settings = Settings(_env_file=None)

    assert settings.environment == "test"
    assert settings.log_level == "DEBUG"
    assert settings.database_url == (
        "postgresql+psycopg://usuario:senha@localhost:5432/banco"
    )
    assert isinstance(settings.secret_key, SecretStr)
    assert settings.secret_key.get_secret_value() == _SECRET_TESTE
    assert settings.jwt_algorithm == "HS512"
    assert settings.access_token_expire_minutes == 15
    assert settings.refresh_token_expire_days == 3


def test_settings_usa_defaults_de_jwt(monkeypatch):
    _definir_ambiente_minimo(monkeypatch)

    settings = Settings(_env_file=None)

    assert settings.jwt_algorithm == "HS256"
    assert settings.access_token_expire_minutes == 30
    assert settings.refresh_token_expire_days == 7


def test_settings_mascara_secret_key_em_representacao(monkeypatch):
    _definir_ambiente_minimo(monkeypatch)

    settings = Settings(_env_file=None)

    assert _SECRET_TESTE not in repr(settings)
    assert _SECRET_TESTE not in str(settings)


def test_settings_exige_database_url(monkeypatch):
    _definir_ambiente_minimo(monkeypatch)
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_settings_exige_secret_key(monkeypatch):
    _definir_ambiente_minimo(monkeypatch)
    monkeypatch.delenv("SECRET_KEY", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_settings_rejeita_secret_key_curta(monkeypatch):
    _definir_ambiente_minimo(monkeypatch)
    monkeypatch.setenv("SECRET_KEY", "curta-demais")

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    assert "pelo menos 32 caracteres" in str(exc_info.value)


def test_settings_rejeita_url_com_driver_nao_assincrono(monkeypatch):
    _definir_ambiente_minimo(monkeypatch)
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql://usuario:senha@localhost:5432/banco"
    )

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    assert "postgresql+psycopg://" in str(exc_info.value)


def test_settings_rejeita_nivel_de_log_invalido(monkeypatch):
    _definir_ambiente_minimo(monkeypatch)
    monkeypatch.setenv("LOG_LEVEL", "VERBOSO")

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    assert "Nível de logging inválido" in str(exc_info.value)


@pytest.mark.parametrize("algoritmo", ["none", "RS256", "HS255", ""])
def test_settings_rejeita_algoritmo_jwt_invalido(monkeypatch, algoritmo):
    _definir_ambiente_minimo(monkeypatch)
    monkeypatch.setenv("JWT_ALGORITHM", algoritmo)

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    assert "JWT_ALGORITHM inválido" in str(exc_info.value)


@pytest.mark.parametrize(
    "variavel",
    ["ACCESS_TOKEN_EXPIRE_MINUTES", "REFRESH_TOKEN_EXPIRE_DAYS"],
)
def test_settings_rejeita_expiracao_nao_positiva(monkeypatch, variavel):
    _definir_ambiente_minimo(monkeypatch)
    monkeypatch.setenv(variavel, "0")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_get_settings_retorna_instancia_em_cache(monkeypatch):
    _definir_ambiente_minimo(monkeypatch)
    get_settings.cache_clear()

    try:
        primeira = get_settings()
        segunda = get_settings()

        assert primeira is segunda
    finally:
        get_settings.cache_clear()


def test_settings_normaliza_environment(monkeypatch):
    _definir_ambiente_minimo(monkeypatch)
    monkeypatch.setenv("ENVIRONMENT", "  Production  ")

    settings = Settings(_env_file=None)

    assert settings.environment == "production"
    assert settings.producao is True


def test_settings_rejeita_environment_vazio(monkeypatch):
    _definir_ambiente_minimo(monkeypatch)
    monkeypatch.setenv("ENVIRONMENT", "   ")

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    assert "ENVIRONMENT não pode ficar vazio" in str(exc_info.value)


def test_settings_remove_espacos_da_secret_key(monkeypatch):
    _definir_ambiente_minimo(monkeypatch)
    monkeypatch.setenv("SECRET_KEY", f"  {_SECRET_TESTE}  ")

    settings = Settings(_env_file=None)

    assert settings.secret_key.get_secret_value() == _SECRET_TESTE


def test_settings_rejeita_secret_key_de_exemplo_em_producao(monkeypatch):
    _definir_ambiente_minimo(monkeypatch)
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv(
        "SECRET_KEY",
        "troque-por-uma-chave-aleatoria-de-32-bytes",
    )

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    assert "SECRET_KEY de exemplo não pode ser usada em produção" in str(exc_info.value)


def test_settings_permite_secret_key_de_exemplo_fora_de_producao(monkeypatch):
    _definir_ambiente_minimo(monkeypatch)
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv(
        "SECRET_KEY",
        "troque-por-uma-chave-aleatoria-de-32-bytes",
    )

    settings = Settings(_env_file=None)

    assert settings.producao is False


def test_documentacao_habilitada_em_desenvolvimento(monkeypatch):
    _definir_ambiente_minimo(monkeypatch)
    monkeypatch.setenv("ENVIRONMENT", "development")

    settings = Settings(_env_file=None)

    assert settings.documentacao_habilitada is True


def test_documentacao_desabilitada_em_producao(monkeypatch):
    _definir_ambiente_minimo(monkeypatch)
    monkeypatch.setenv("ENVIRONMENT", "production")

    settings = Settings(_env_file=None)

    assert settings.documentacao_habilitada is False


def test_docs_enabled_sobrescreve_producao(monkeypatch):
    _definir_ambiente_minimo(monkeypatch)
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("DOCS_ENABLED", "true")

    settings = Settings(_env_file=None)

    assert settings.documentacao_habilitada is True


def test_settings_usa_defaults_de_rate_limit(monkeypatch):
    _definir_ambiente_minimo(monkeypatch)

    settings = Settings(_env_file=None)

    assert settings.auth_rate_limit_enabled is True
    assert settings.auth_rate_limit_attempts == 10
    assert settings.auth_rate_limit_window_seconds == 60


@pytest.mark.parametrize(
    "variavel",
    ["AUTH_RATE_LIMIT_ATTEMPTS", "AUTH_RATE_LIMIT_WINDOW_SECONDS"],
)
def test_settings_rejeita_rate_limit_nao_positivo(monkeypatch, variavel):
    _definir_ambiente_minimo(monkeypatch)
    monkeypatch.setenv(variavel, "0")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_configuracao_inicial_nao_exige_variaveis_obrigatorias(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("CORS_ORIGINS", raising=False)

    configuracao = ConfiguracaoInicial(_env_file=None)

    assert configuracao.lista_cors == ()


def test_configuracao_inicial_normaliza_origens_cors(monkeypatch):
    monkeypatch.setenv(
        "CORS_ORIGINS",
        " https://app.exemplo.com/ , http://localhost:3000 , , ",
    )

    configuracao = ConfiguracaoInicial(_env_file=None)

    assert configuracao.lista_cors == (
        "https://app.exemplo.com",
        "http://localhost:3000",
    )
