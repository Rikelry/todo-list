"""Testes unitários dos schemas de usuário e autenticação."""

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from app.schemas.auth import LoginRequest, RenovarRequest, SairRequest, TokenResponse
from app.schemas.usuario import Usuario, UsuarioCreate
from pydantic import SecretStr, ValidationError

pytestmark = pytest.mark.unit


def test_usuario_create_aceita_email_e_senha_validos():
    dados = UsuarioCreate(email="Usuario@Exemplo.com", senha="senha-segura-123")

    assert str(dados.email) == "Usuario@exemplo.com"
    assert isinstance(dados.senha, SecretStr)
    assert dados.senha.get_secret_value() == "senha-segura-123"
    assert "senha-segura-123" not in repr(dados)
    assert "senha-segura-123" not in str(dados)


@pytest.mark.parametrize("senha", ["", "1234567", "x" * 129])
def test_usuario_create_rejeita_senha_fora_dos_limites(senha):
    with pytest.raises(ValidationError) as exc_info:
        UsuarioCreate(email="usuario@exemplo.com", senha=senha)

    if senha:
        assert senha not in str(exc_info.value)


def test_usuario_create_rejeita_email_invalido():
    with pytest.raises(ValidationError):
        UsuarioCreate(email="nao-e-email", senha="senha-segura-123")


def test_usuario_create_rejeita_campo_desconhecido():
    with pytest.raises(ValidationError):
        UsuarioCreate(
            email="usuario@exemplo.com",
            senha="senha-segura-123",
            usuario_id=1,
        )


def test_usuario_publico_nao_exige_nem_expoe_senha_hash():
    agora = datetime.now(UTC)
    usuario = Usuario(
        id=1,
        email="usuario@exemplo.com",
        ativo=True,
        data_criacao=agora,
        data_atualizacao=agora,
    )

    dados = usuario.model_dump()
    assert dados == {
        "id": 1,
        "email": "usuario@exemplo.com",
        "ativo": True,
        "data_criacao": agora,
        "data_atualizacao": agora,
    }
    assert "senha_hash" not in dados

    modelo = SimpleNamespace(
        id=1,
        email="usuario@exemplo.com",
        senha_hash="segredo-nunca-exposto",
        ativo=True,
        data_criacao=agora,
        data_atualizacao=agora,
    )
    validado = Usuario.model_validate(modelo)
    assert "senha_hash" not in validado.model_dump()


@pytest.mark.parametrize("senha", ["", "1234567", "x" * 7])
def test_login_request_rejeita_senha_fora_dos_limites(senha):
    with pytest.raises(ValidationError):
        LoginRequest(email="usuario@exemplo.com", senha=senha)


def test_login_request_aceita_senha_com_exatamente_8_caracteres():
    login = LoginRequest(email="usuario@exemplo.com", senha="12345678")

    assert isinstance(login.senha, SecretStr)
    assert login.senha.get_secret_value() == "12345678"


def test_login_request_aceita_senha_com_128_caracteres():
    senha = "x" * 128
    login = LoginRequest(email="usuario@exemplo.com", senha=senha)

    assert login.senha.get_secret_value() == senha


def test_login_request_rejeita_senha_com_mais_de_128_caracteres():
    with pytest.raises(ValidationError):
        LoginRequest(email="usuario@exemplo.com", senha="x" * 129)


def test_login_request_usa_secret_str_e_rejeita_campos_extras():
    login = LoginRequest(email="usuario@exemplo.com", senha="senha-segura")

    assert isinstance(login.senha, SecretStr)
    assert "senha-segura" not in repr(login)
    with pytest.raises(ValidationError):
        LoginRequest(email="usuario@exemplo.com", senha="senha", extra=1)


@pytest.mark.parametrize("classe", [RenovarRequest, SairRequest])
def test_requests_de_refresh_aceitam_token_e_rejeitam_campos_extras(classe):
    dados = classe(refresh_token="token-de-exemplo")

    assert isinstance(dados.refresh_token, SecretStr)
    assert dados.refresh_token.get_secret_value() == "token-de-exemplo"
    assert "token-de-exemplo" not in repr(dados)
    with pytest.raises(ValidationError):
        classe(refresh_token="token", campo_extra="indevido")
    with pytest.raises(ValidationError):
        classe(refresh_token="")


def test_token_response_expoe_par_de_tokens_e_tipo_bearer():
    resposta = TokenResponse(access_token="access", refresh_token="refresh")

    assert resposta.model_dump() == {
        "access_token": "access",
        "refresh_token": "refresh",
        "token_type": "bearer",
    }
