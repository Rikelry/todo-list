"""Handlers que traduzem exceções da aplicação em respostas JSON."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.exceptions import AppError

logger = logging.getLogger(__name__)

_CAMPOS_SENSIVEIS = frozenset({"senha", "refresh_token", "access_token"})


def tratar_app_error(request: Request, exc: AppError) -> JSONResponse:
    """Converte uma exceção de domínio em uma resposta JSON.

    Usa o ``status_code``, o ``detail`` e os cabeçalhos opcionais da própria
    exceção, garantindo que serviços não precisem conhecer o FastAPI para
    sinalizar erros.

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


def _sanitizar_erros_validacao(
    erros: list[dict[str, Any]],
    caminho: str = "",
) -> list[dict[str, Any]]:
    """Remove valores de entrada de erros ``422`` em campos sensíveis.

    Args:
        erros: Lista bruta produzida por ``RequestValidationError.errors()``.
        caminho: Caminho da requisição que originou o erro. Em rotas de
            autenticação, qualquer erro de corpo é tratado como sensível.

    Returns:
        list[dict[str, Any]]: Cópia dos erros sem o campo ``input`` quando o
        caminho do erro envolve senha, token ou corpo de autenticação.
    """
    rota_autenticacao = caminho.startswith("/auth/")
    sanitizados: list[dict[str, Any]] = []
    for erro in erros:
        copia = dict(erro)
        localizacao = copia.get("loc", ())
        corpo_sensivel = (
            rota_autenticacao and bool(localizacao) and localizacao[0] == "body"
        )
        if corpo_sensivel or any(parte in _CAMPOS_SENSIVEIS for parte in localizacao):
            copia.pop("input", None)
        sanitizados.append(copia)
    return sanitizados


def tratar_request_validation_error(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Responde ``422`` sem ecoar senhas ou tokens em erros de validação.

    Args:
        request: Requisição HTTP que originou o erro.
        exc: Erro de validação de corpo, query, path ou cabeçalho.

    Returns:
        JSONResponse: Resposta ``422`` com a lista ``detail`` de erros, sem o
        campo ``input`` nos campos sensíveis.
    """
    erros = _sanitizar_erros_validacao(
        list(exc.errors()),
        request.url.path,
    )
    return JSONResponse(
        status_code=422,
        content={"detail": jsonable_encoder(erros)},
    )


def tratar_erro_nao_tratado(request: Request, exc: Exception) -> JSONResponse:
    """Responde com erro 500 sem expor detalhes internos.

    Registra apenas método, caminho e tipo da exceção para não vazar corpo de
    requisição, senhas, tokens, parâmetros SQL ou hashes em logs.

    Args:
        request: Requisição HTTP que originou o erro.
        exc: Exceção não prevista capturada pelo handler.

    Returns:
        JSONResponse: Resposta ``500`` com o corpo
        ``{"detail": "Erro interno do servidor"}``.
    """
    logger.error(
        "Erro não tratado em %s %s (%s)",
        request.method,
        request.url.path,
        type(exc).__name__,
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
        tratadas por :func:`tratar_app_error`. Erros de validação do FastAPI
        passam por :func:`tratar_request_validation_error`, que remove entradas
        sensíveis. Qualquer outra exceção não tratada é encaminhada para
        :func:`tratar_erro_nao_tratado`, que responde ``500`` sem detalhes
        internos.
    """
    application.add_exception_handler(AppError, tratar_app_error)
    application.add_exception_handler(
        RequestValidationError,
        tratar_request_validation_error,
    )
    application.add_exception_handler(Exception, tratar_erro_nao_tratado)
