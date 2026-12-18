"""Testes unitários das primitivas de segurança."""

from datetime import UTC, datetime, timedelta

import jwt
import pytest
from app.core.config import get_settings
from app.core.exceptions import TokenInvalidoError
from app.core.security import (
    criar_access_token,
    criar_refresh_token,
    decodificar_token,
    gerar_hash_refresh_token,
    gerar_hash_senha,
    gerar_hash_senha_sync,
    verificar_senha,
    verificar_senha_sync,
)

pytestmark = pytest.mark.unit

_SECRET_TESTE = "chave-secreta-de-teste-com-mais-de-32-caracteres"


@pytest.fixture(autouse=True)
def ambiente_seguranca(monkeypatch):
    """Define configurações JWT determinísticas para os testes."""
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://usuario:senha@localhost:5432/banco"
    )
    monkeypatch.setenv("SECRET_KEY", _SECRET_TESTE)
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    monkeypatch.setenv("REFRESH_TOKEN_EXPIRE_DAYS", "7")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_hash_argon2_nao_contem_senha_e_verifica_corretamente():
    senha = "senha-segura-123"
    hash_senha = gerar_hash_senha_sync(senha)

    assert senha not in hash_senha
    assert hash_senha.startswith("$argon2id$")
    assert verificar_senha_sync(senha, hash_senha) is True
    assert verificar_senha_sync("senha-errada", hash_senha) is False


def test_hashes_argon2_sao_diferentes_para_a_mesma_senha():
    senha = "senha-segura-123"

    primeiro = gerar_hash_senha_sync(senha)
    segundo = gerar_hash_senha_sync(senha)

    assert primeiro != segundo
    assert verificar_senha_sync(senha, primeiro) is True
    assert verificar_senha_sync(senha, segundo) is True


def test_verificar_senha_com_hash_invalido_retorna_falso():
    assert verificar_senha_sync("senha", "hash-invalido") is False


async def test_gerar_e_verificar_senha_assincronos():
    senha = "senha-assincrona-123"

    hash_senha = await gerar_hash_senha(senha)

    assert senha not in hash_senha
    assert await verificar_senha(senha, hash_senha) is True
    assert await verificar_senha("outra-senha", hash_senha) is False


def test_criar_e_decodificar_access_token():
    agora = datetime.now(UTC) - timedelta(minutes=1)

    token = criar_access_token(42, agora=agora)
    dados = decodificar_token(token, "access")

    assert dados.usuario_id == 42
    assert dados.tipo == "access"
    assert dados.jti


def test_access_e_refresh_tokens_sao_diferentes_e_tipados():
    acesso = criar_access_token(1)
    refresh = criar_refresh_token(1)

    assert acesso != refresh
    assert decodificar_token(acesso, "access").tipo == "access"
    assert decodificar_token(refresh, "refresh").tipo == "refresh"

    with pytest.raises(TokenInvalidoError):
        decodificar_token(acesso, "refresh")

    with pytest.raises(TokenInvalidoError):
        decodificar_token(refresh, "access")


def test_refresh_tokens_geram_jti_unico():
    primeiro = decodificar_token(criar_refresh_token(1), "refresh")
    segundo = decodificar_token(criar_refresh_token(1), "refresh")

    assert primeiro.jti != segundo.jti


def test_decodificar_rejeita_token_expirado():
    passado = datetime.now(UTC) - timedelta(hours=1)
    token = criar_access_token(1, agora=passado)

    with pytest.raises(TokenInvalidoError):
        decodificar_token(token, "access")


def test_decodificar_rejeita_assinatura_invalida(monkeypatch):
    token = criar_access_token(1)
    monkeypatch.setenv("SECRET_KEY", "outra-chave-secreta-com-mais-de-32-caracteres")
    get_settings.cache_clear()

    with pytest.raises(TokenInvalidoError) as exc_info:
        decodificar_token(token, "access")

    assert "outra-chave" not in str(exc_info.value)


def test_decodificar_rejeita_token_malformado():
    with pytest.raises(TokenInvalidoError):
        decodificar_token("nao-e-um-jwt", "access")


def test_decodificar_rejeita_claims_obrigatorias_ausentes():
    settings = get_settings()
    token = jwt.encode(
        {"sub": "1", "type": "access"},
        settings.secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(TokenInvalidoError):
        decodificar_token(token, "access")


@pytest.mark.parametrize("valor_sub", ["abc", "0", "-1"])
def test_decodificar_rejeita_sub_invalido(valor_sub):
    settings = get_settings()
    payload = {
        "sub": valor_sub,
        "type": "access",
        "jti": "abc",
        "iat": int(datetime.now(UTC).timestamp()),
        "exp": int((datetime.now(UTC) + timedelta(minutes=5)).timestamp()),
    }
    token = jwt.encode(
        payload,
        settings.secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(TokenInvalidoError):
        decodificar_token(token, "access")


def test_hash_refresh_token_e_sha256_hexadecimal_deterministico():
    token = "refresh-token-de-exemplo"
    import hashlib

    esperado = hashlib.sha256(token.encode("utf-8")).hexdigest()
    hash_um = gerar_hash_refresh_token(token)
    hash_dois = gerar_hash_refresh_token(token)

    assert hash_um == hash_dois == esperado
    assert len(hash_um) == 64
    assert token not in hash_um
