"""Primitivas de segurança: hash Argon2, JWT e hash SHA-256 de tokens.

As funções deste módulo não acessam banco de dados nem contêm regras de
negócio. O hash e a verificação de senhas são oferecidos em versões síncronas
(para uso direto em testes) e assíncronas, que executam o custo computacional
do Argon2 em threadpool para não bloquear o event loop.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from hashlib import sha256
from typing import Literal
from uuid import uuid4

import jwt
from anyio import to_thread
from pwdlib import PasswordHash
from pwdlib.exceptions import PwdlibError

from app.core.config import get_settings
from app.core.exceptions import TokenInvalidoError

TipoToken = Literal["access", "refresh"]


@dataclass(frozen=True, slots=True)
class TokenDecodificado:
    """Dados validados extraídos de um JWT.

    Attributes:
        usuario_id: Identificador do usuário extraído da claim ``sub``.
        jti: Identificador único do token extraído da claim ``jti``.
        tipo: Tipo do token (``"access"`` ou ``"refresh"``).
    """

    usuario_id: int
    jti: str
    tipo: str


@lru_cache
def _obter_hasher_senhas() -> PasswordHash:
    """Retorna o hasher Argon2id recomendado, criado uma única vez.

    Returns:
        PasswordHash: Hasher configurado com os parâmetros recomendados do
        ``pwdlib``.
    """
    return PasswordHash.recommended()


def gerar_hash_senha_sync(senha: str) -> str:
    """Gera o hash Argon2 de uma senha, de forma síncrona.

    Args:
        senha: Senha em texto puro.

    Returns:
        str: Hash Argon2id completo, incluindo parâmetros e salt.
    """
    return _obter_hasher_senhas().hash(senha)


async def gerar_hash_senha(senha: str) -> str:
    """Gera o hash Argon2 de uma senha em threadpool.

    Args:
        senha: Senha em texto puro.

    Returns:
        str: Hash Argon2id completo.
    """
    return await to_thread.run_sync(gerar_hash_senha_sync, senha)


def verificar_senha_sync(senha: str, senha_hash: str) -> bool:
    """Verifica uma senha contra um hash Argon2, de forma síncrona.

    Args:
        senha: Senha em texto puro informada no login.
        senha_hash: Hash armazenado no banco.

    Returns:
        bool: ``True`` quando a senha confere; ``False`` para senha incorreta
        ou hash inválido/não reconhecido.
    """
    try:
        return _obter_hasher_senhas().verify(senha, senha_hash)
    except PwdlibError, ValueError, TypeError:
        return False


async def verificar_senha(senha: str, senha_hash: str) -> bool:
    """Verifica uma senha contra um hash Argon2 em threadpool.

    Args:
        senha: Senha em texto puro informada no login.
        senha_hash: Hash armazenado no banco.

    Returns:
        bool: ``True`` quando a senha confere; ``False`` caso contrário.
    """
    return await to_thread.run_sync(verificar_senha_sync, senha, senha_hash)


def _criar_token(
    usuario_id: int,
    tipo: TipoToken,
    expira: timedelta,
    agora: datetime | None = None,
    jti: str | None = None,
) -> str:
    """Cria um JWT assinado com as claims padronizadas da aplicação.

    Args:
        usuario_id: Identificador do usuário que será gravado em ``sub``.
        tipo: Tipo do token (``"access"`` ou ``"refresh"``).
        expira: Tempo de validade a partir de ``agora``.
        agora: Instante atual, usado em testes determinísticos.
        jti: Identificador único opcional; quando omitido, é gerado um UUID.

    Returns:
        str: JWT assinado.
    """
    settings = get_settings()
    instante = agora or datetime.now(UTC)
    payload = {
        "sub": str(usuario_id),
        "type": tipo,
        "jti": jti or uuid4().hex,
        "iat": int(instante.timestamp()),
        "exp": int((instante + expira).timestamp()),
    }
    return jwt.encode(
        payload,
        settings.secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def criar_access_token(
    usuario_id: int,
    agora: datetime | None = None,
) -> str:
    """Cria um Access Token JWT para o usuário.

    Args:
        usuario_id: Identificador do usuário.
        agora: Instante atual opcional para testes.

    Returns:
        str: Access Token assinado.
    """
    settings = get_settings()
    return _criar_token(
        usuario_id,
        "access",
        timedelta(minutes=settings.access_token_expire_minutes),
        agora,
    )


def criar_refresh_token(
    usuario_id: int,
    agora: datetime | None = None,
) -> str:
    """Cria um Refresh Token JWT para o usuário.

    Args:
        usuario_id: Identificador do usuário.
        agora: Instante atual opcional para testes.

    Returns:
        str: Refresh Token assinado com ``jti`` único.
    """
    settings = get_settings()
    return _criar_token(
        usuario_id,
        "refresh",
        timedelta(days=settings.refresh_token_expire_days),
        agora,
    )


def decodificar_token(token: str, tipo_esperado: TipoToken) -> TokenDecodificado:
    """Valida assinatura, expiração, tipo e claims de um JWT.

    Args:
        token: JWT recebido do cliente.
        tipo_esperado: Tipo exigido (``"access"`` ou ``"refresh"``).

    Returns:
        TokenDecodificado: Dados validados do token.

    Raises:
        TokenInvalidoError: Quando o token é inválido, expirado, está assinado
            com outra chave/algoritmo, possui tipo diferente do esperado ou não
            contém as claims obrigatórias válidas.
    """
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.secret_key.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            options={
                "require": ["sub", "type", "jti", "iat", "exp"],
            },
        )
        if payload.get("type") != tipo_esperado:
            raise TokenInvalidoError()

        sub = payload.get("sub")
        jti = payload.get("jti")
        if not isinstance(sub, str) or not isinstance(jti, str) or not jti:
            raise TokenInvalidoError()

        usuario_id = int(sub)
        if usuario_id <= 0:
            raise TokenInvalidoError()

        return TokenDecodificado(
            usuario_id=usuario_id,
            jti=jti,
            tipo=tipo_esperado,
        )
    except TokenInvalidoError:
        raise
    except jwt.InvalidTokenError, ValueError, TypeError:
        raise TokenInvalidoError() from None


def gerar_hash_refresh_token(token: str) -> str:
    """Calcula o hash SHA-256 hexadecimal de um Refresh Token.

    Args:
        token: Refresh Token em texto puro.

    Returns:
        str: Digest SHA-256 em hexadecimal com 64 caracteres.

    Notes:
        O hash é determinístico para permitir busca por igualdade no banco. O
        token puro nunca deve ser persistido ou registrado em logs.
    """
    return sha256(token.encode("utf-8")).hexdigest()
