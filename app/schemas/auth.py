"""Schemas Pydantic de autenticação com Access e Refresh Tokens JWT."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr


class LoginRequest(BaseModel):
    """Credenciais de entrada de ``POST /auth/entrar``.

    Attributes:
        email: E-mail informado pelo usuário.
        senha: Senha em texto puro, preservada como ``SecretStr``; o mesmo
            contrato de tamanho (8 a 128 caracteres) da criação de usuário.
    """

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    email: EmailStr
    senha: SecretStr = Field(min_length=8, max_length=128)


class RenovarRequest(BaseModel):
    """Corpo de ``POST /auth/renovar`` com o Refresh Token atual.

    Attributes:
        refresh_token: Refresh Token JWT em texto puro, preservado como
            ``SecretStr`` para não aparecer em representações ou erros.
    """

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    refresh_token: SecretStr = Field(min_length=1, max_length=4096)


class SairRequest(BaseModel):
    """Corpo de ``POST /auth/sair`` com o Refresh Token a revogar.

    Attributes:
        refresh_token: Refresh Token JWT em texto puro, preservado como
            ``SecretStr`` para não aparecer em representações ou erros.
    """

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    refresh_token: SecretStr = Field(min_length=1, max_length=4096)


class TokenResponse(BaseModel):
    """Par de tokens emitido no login e na renovação.

    Attributes:
        access_token: Access Token JWT de curta duração.
        refresh_token: Refresh Token JWT de longa duração, persistido no banco
            apenas como hash SHA-256.
        token_type: Esquema de autenticação HTTP, sempre ``"bearer"``.
    """

    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
