"""Testes unitários das exceções de domínio e dos handlers de erro."""

import json
import logging

import pytest
from app.core.exceptions import (
    AppError,
    NaoEncontradoError,
    TarefaNaoEncontradaError,
)
from app.core.handlers import (
    register_exception_handlers,
    tratar_app_error,
    tratar_erro_nao_tratado,
)
from fastapi import FastAPI
from starlette.requests import Request

pytestmark = pytest.mark.unit


def _criar_request(metodo: str = "GET", caminho: str = "/tarefas/99") -> Request:
    """Monta uma requisição mínima para testar handlers sem HTTP real."""
    return Request(
        {
            "type": "http",
            "method": metodo,
            "path": caminho,
            "headers": [],
            "query_string": b"",
        }
    )


def test_app_error_tem_status_e_detail_padrao():
    erro = AppError()

    assert erro.status_code == 500
    assert erro.detail == "Erro interno do servidor"


def test_app_error_permite_sobrescrever_detail_e_status():
    erro = AppError("Dados inválidos", status_code=422)

    assert erro.status_code == 422
    assert erro.detail == "Dados inválidos"


def test_tarefa_nao_encontrada_herda_de_nao_encontrado():
    erro = TarefaNaoEncontradaError()

    assert isinstance(erro, NaoEncontradoError)
    assert isinstance(erro, AppError)
    assert erro.status_code == 404
    assert erro.detail == "Tarefa não encontrada"


def test_handler_app_error_retorna_status_e_detail_da_excecao():
    resposta = tratar_app_error(_criar_request(), TarefaNaoEncontradaError())

    assert resposta.status_code == 404
    assert json.loads(resposta.body) == {"detail": "Tarefa não encontrada"}


def test_handler_erro_nao_tratado_retorna_500_sem_vazar_detalhes(caplog):
    with caplog.at_level(logging.ERROR):
        resposta = tratar_erro_nao_tratado(
            _criar_request("POST", "/tarefas"),
            RuntimeError("detalhe interno sensível"),
        )

    assert resposta.status_code == 500
    corpo = json.loads(resposta.body)
    assert corpo == {"detail": "Erro interno do servidor"}
    assert "detalhe interno sensível" not in json.dumps(corpo)
    assert any(registro.levelno == logging.ERROR for registro in caplog.records)


def test_register_exception_handlers_registra_ambos_os_handlers():
    aplicacao = FastAPI()

    register_exception_handlers(aplicacao)

    assert aplicacao.exception_handlers[AppError] is tratar_app_error
    assert aplicacao.exception_handlers[Exception] is tratar_erro_nao_tratado
