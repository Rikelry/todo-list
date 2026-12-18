"""Handlers que traduzem exceções da aplicação em respostas JSON."""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.exceptions import AppError

logger = logging.getLogger(__name__)


def tratar_app_error(request: Request, exc: AppError) -> JSONResponse:
    """Converte uma exceção de domínio em uma resposta JSON.

    Usa o ``status_code`` e o ``detail`` da própria exceção, garantindo que
    serviços não precisem conhecer o FastAPI para sinalizar erros.

    Args:
        request: Requisição HTTP que originou o erro.
        exc: Exceção de domínio capturada pelo handler.

    Returns:
        JSONResponse: Resposta com o status da exceção e o corpo
        ``{"detail": <mensagem>}``.

    Notes:
        O campo ``detail`` preserva o formato de erro usado pelo FastAPI e
        pelos clientes já existentes da API.
    """
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=exc.headers,
    )


def tratar_erro_nao_tratado(request: Request, exc: Exception) -> JSONResponse:
    """Responde com erro 500 sem expor detalhes internos.

    Registra o traceback no log da aplicação e devolve uma mensagem genérica
    ao cliente, evitando vazamento de informações internas.

    Args:
        request: Requisição HTTP que originou o erro.
        exc: Exceção não prevista capturada pelo handler.

    Returns:
        JSONResponse: Resposta ``500`` com o corpo
        ``{"detail": "Erro interno do servidor"}``.
    """
    logger.error(
        "Erro não tratado em %s %s",
        request.method,
        request.url.path,
        exc_info=exc,
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Erro interno do servidor"},
    )


def register_exception_handlers(application: FastAPI) -> None:
    """Registra os handlers globais de exceção na aplicação.

    Args:
        application: Instância do FastAPI que receberá os handlers.

    Notes:
        Exceções derivadas de :class:`~app.core.exceptions.AppError` são
        tratadas por :func:`tratar_app_error`. Qualquer outra exceção não
        tratada é encaminhada para :func:`tratar_erro_nao_tratado`, que
        registra o erro e responde ``500`` sem detalhes internos.
    """
    application.add_exception_handler(AppError, tratar_app_error)
    application.add_exception_handler(Exception, tratar_erro_nao_tratado)
