"""Rotas de healthcheck da aplicação."""

import asyncio

from fastapi import APIRouter, Response, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import SessaoDb

router = APIRouter(tags=["health"])

_RESPOSTA_503 = {503: {"description": "Banco de dados indisponível"}}


@router.get(
    "/health",
    summary="Verifica a saúde da aplicação",
    response_description="Status da aplicação",
)
def health_check() -> dict[str, str]:
    """Indica que o processo da API está saudável.

    Returns:
        dict[str, str]: Objeto ``{"status": "ok"}``.

    Notes:
        A verificação continua sendo um liveness check simples do processo:
        não consulta o banco de dados nem altera o contrato ``{"status": "ok"}``.
    """
    return {"status": "ok"}


@router.get(
    "/ready",
    summary="Verifica se a aplicação está pronta para receber tráfego",
    response_description="Status de prontidão da aplicação",
    responses=_RESPOSTA_503,
)
async def readiness_check(
    sessao: SessaoDb,
    response: Response,
) -> dict[str, str]:
    """Verifica a conectividade com o PostgreSQL.

    Args:
        sessao: Sessão assíncrona exclusiva desta requisição.
        response: Resposta HTTP usada para ajustar o status em caso de falha.

    Returns:
        dict[str, str]: ``{"status": "ready"}`` quando o banco responde, ou
        ``{"status": "unavailable"}`` quando a verificação falha.

    Notes:
        A consulta usa ``SELECT 1`` com timeout curto. Falhas de conexão ou de
        execução retornam ``503`` sem expor detalhes internos. O liveness
        continua separado em ``/health`` para não reiniciar o processo por
        indisponibilidade temporária do banco.
    """
    try:
        async with asyncio.timeout(2):
            await sessao.execute(text("SELECT 1"))
    except SQLAlchemyError, TimeoutError:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "unavailable"}

    return {"status": "ready"}
