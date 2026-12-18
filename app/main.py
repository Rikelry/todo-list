"""Ponto de entrada e configuração da aplicação FastAPI."""

import logging

from fastapi import FastAPI

from app.api.routes.health import router as health_router
from app.api.routes.tarefas import router as tarefas_router
from app.core.handlers import register_exception_handlers
from app.core.logging import configure_logging

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    """Cria e configura a aplicação FastAPI.

    Configura o logging, registra os handlers globais de exceção, inclui os
    roteadores de tarefas e de healthcheck e declara a rota raiz de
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
        version="0.2.0",
    )

    register_exception_handlers(application)
    application.include_router(health_router)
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
