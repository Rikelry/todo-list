"""Ponto de entrada da aplicação FastAPI."""

import logging

from fastapi import FastAPI

from app.api.routes.tarefas import router as tarefas_router
from app.core.handlers import register_exception_handlers
from app.core.logging import configure_logging

logger = logging.getLogger(__name__)

configure_logging()

app = FastAPI(
    title="To-Do List API",
    description="API para gerenciamento de tarefas",
    version="1.0.0",
)


# TRATAMENTO DE ERROS
register_exception_handlers(app)


# REGISTRO DAS ROTAS
app.include_router(tarefas_router)


# ROTA PRINCIPAL
@app.get("/")
def root():
    return {"message": "Bem-vindo à To-Do List API!"}
