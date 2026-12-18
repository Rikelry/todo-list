"""Dependências compartilhadas pelas rotas FastAPI."""

from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_session_factory


async def obter_sessao() -> AsyncGenerator[AsyncSession]:
    """Fornece uma sessão assíncrona exclusiva para cada requisição.

    Yields:
        AsyncSession: Sessão aberta pela fábrica da aplicação.

    Notes:
        A sessão é sempre fechada ao final da requisição, mesmo em caso de
        exceção, quando é feito ``rollback`` antes de propagar o erro. Uma nova
        sessão é criada a cada requisição, nunca sendo compartilhada entre elas.
    """
    fabrica = get_session_factory()
    async with fabrica() as sessao:
        try:
            yield sessao
        except Exception:
            await sessao.rollback()
            raise


SessaoDb = Annotated[AsyncSession, Depends(obter_sessao)]
