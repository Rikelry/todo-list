"""Ponto de entrada e configuração da aplicação FastAPI."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.auth import router as auth_router
from app.api.routes.health import router as health_router
from app.api.routes.tarefas import router as tarefas_router
from app.core.config import ConfiguracaoInicial, get_settings
from app.core.handlers import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import (
    CabecalhosSegurancaMiddleware,
    ControleDocumentacaoMiddleware,
)
from app.database.session import dispose_engine

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Gerencia o ciclo de vida dos recursos da aplicação.

    Yields:
        None: Controle durante toda a vida útil da aplicação.

    Notes:
        No startup, valida as configurações obrigatórias e aplica o nível de
        logging validado. No encerramento, descarta o pool de conexões da
        engine assíncrona para liberar os recursos do PostgreSQL de forma
        ordenada.

    Raises:
        ValidationError: Quando alguma configuração obrigatória está ausente
            ou possui valor inválido, impedindo o startup da aplicação.
    """
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info("Ambiente de execução: %s", settings.environment)

    yield
    await dispose_engine()


def create_app() -> FastAPI:
    """Cria e configura a aplicação FastAPI.

    Configura o logging, registra os handlers globais de exceção, inclui os
    roteadores de autenticação, tarefas e healthcheck e declara a rota raiz de
    boas-vindas.

    Returns:
        FastAPI: Aplicação configurada e pronta para receber requisições.

    Notes:
        A instância é criada no nível do módulo (``app = create_app()``) para
        manter ``app.main:app`` disponível ao Uvicorn, ao FastAPI CLI, ao
        TestClient e ao autodoc do Sphinx.
    """
    configure_logging()

    application = FastAPI(
        title="To-Do List API",
        description="API REST para gerenciamento de tarefas",
        version="0.4.0",
        lifespan=lifespan,
    )

    register_exception_handlers(application)

    origens_cors = ConfiguracaoInicial().lista_cors
    if origens_cors:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=list(origens_cors),
            allow_credentials=False,
            allow_methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type"],
            max_age=600,
        )

    application.add_middleware(ControleDocumentacaoMiddleware)
    application.add_middleware(CabecalhosSegurancaMiddleware)

    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(tarefas_router)

    @application.get(
        "/",
        tags=["geral"],
        summary="Mensagem inicial da API",
    )
    def root() -> dict[str, str]:
        """Retorna a mensagem de boas-vindas da API.

        Returns:
            dict[str, str]: Mensagem inicial exibida na raiz do serviço.
        """
        return {"message": "Bem-vindo à To-Do List API!"}

    logger.info("Aplicação %s inicializada", application.title)
    return application


app = create_app()
