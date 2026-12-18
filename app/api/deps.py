"""Dependências compartilhadas pelas rotas FastAPI."""

from collections.abc import AsyncGenerator
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    NaoAutenticadoError,
    TokenInvalidoError,
)
from app.core.security import decodificar_token
from app.database.session import get_session_factory
from app.repositories.usuario import UsuarioRepository

esquema_bearer = HTTPBearer(
    auto_error=False,
    scheme_name="BearerAuth",
    description="Access Token JWT enviado no cabeçalho Authorization: Bearer <token>",
)


@dataclass(frozen=True, slots=True)
class UsuarioAutenticado:
    """Dados mínimos do usuário autenticado disponíveis às rotas.

    Attributes:
        id: Identificador único do usuário.
        email: E-mail normalizado do usuário.
    """

    id: int
    email: str


async def obter_sessao() -> AsyncGenerator[AsyncSession]:
    """Fornece uma sessão assíncrona exclusiva para cada requisição.

    Yields:
        AsyncSession: Sessão aberta pela fábrica da aplicação.

    Notes:
        A sessão é sempre fechada ao final da requisição, mesmo em caso de
        exceção. Quando há transação ativa no momento da exceção, é feito
        ``rollback`` antes de propagar o erro. Uma nova sessão é criada a cada
        requisição, nunca sendo compartilhada entre elas.
    """
    fabrica = get_session_factory()
    async with fabrica() as sessao:
        try:
            yield sessao
        except Exception:
            if sessao.in_transaction():
                await sessao.rollback()
            raise


SessaoDb = Annotated[AsyncSession, Depends(obter_sessao)]


async def obter_usuario_atual(
    credenciais: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(esquema_bearer),
    ],
    sessao: SessaoDb,
) -> UsuarioAutenticado:
    """Valida o Access Token Bearer e carrega o usuário autenticado.

    Args:
        credenciais: Credenciais extraídas do cabeçalho ``Authorization``.
        sessao: Sessão assíncrona exclusiva da requisição.

    Returns:
        UsuarioAutenticado: Identificador e e-mail do usuário autenticado.

    Raises:
        NaoAutenticadoError: Quando o cabeçalho Bearer está ausente ou é
            inválido.
        TokenInvalidoError: Quando o JWT é inválido, expirado, não é do tipo
            ``access`` ou o usuário não existe/está inativo.

    Notes:
        A consulta ao usuário abre e encerra sua própria transação na sessão
        compartilhada, permitindo que o service da rota inicie depois uma nova
        transação na mesma ``AsyncSession`` sem conflito.
    """
    if (
        credenciais is None
        or credenciais.scheme.lower() != "bearer"
        or not credenciais.credentials
    ):
        raise NaoAutenticadoError()

    dados = decodificar_token(credenciais.credentials, "access")
    async with sessao.begin():
        usuario = await UsuarioRepository(sessao).buscar_por_id(dados.usuario_id)

    if usuario is None or not usuario.ativo:
        raise TokenInvalidoError()

    return UsuarioAutenticado(id=usuario.id, email=usuario.email)


UsuarioAtual = Annotated[UsuarioAutenticado, Depends(obter_usuario_atual)]
