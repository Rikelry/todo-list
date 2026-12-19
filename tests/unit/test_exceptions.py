"""Testes unitários das exceções de domínio e dos handlers de erro."""

import json
import logging

import pytest
from app.core.exceptions import (
    AppError,
    CredenciaisInvalidasError,
    MuitasTentativasError,
    NaoAutenticadoError,
    NaoEncontradoError,
    RefreshTokenInvalidoError,
    TarefaNaoEncontradaError,
    TokenInvalidoError,
    UsuarioJaCadastradoError,
)
from app.core.handlers import (
    register_exception_handlers,
    tratar_app_error,
    tratar_erro_nao_tratado,
    tratar_request_validation_error,
)
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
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


@pytest.mark.parametrize(
    ("classe", "status", "detail"),
    [
        (NaoAutenticadoError, 401, "Autenticação necessária"),
        (TokenInvalidoError, 401, "Token inválido ou expirado"),
        (CredenciaisInvalidasError, 401, "Credenciais inválidas"),
        (RefreshTokenInvalidoError, 401, "Refresh Token inválido ou expirado"),
        (UsuarioJaCadastradoError, 409, "E-mail já cadastrado"),
    ],
)
def test_excecoes_de_autenticacao_tem_status_detail_e_headers(
    classe,
    status,
    detail,
):
    erro = classe()

    assert erro.status_code == status
    assert erro.detail == detail
    if status == 401:
        assert erro.headers == {"WWW-Authenticate": "Bearer"}


def test_handler_app_error_retorna_status_e_detail_da_excecao():
    resposta = tratar_app_error(_criar_request(), TarefaNaoEncontradaError())

    assert resposta.status_code == 404
    assert json.loads(resposta.body) == {"detail": "Tarefa não encontrada"}


def test_handler_app_error_inclui_www_authenticate_quando_definido():
    resposta = tratar_app_error(_criar_request(), TokenInvalidoError())

    assert resposta.status_code == 401
    assert resposta.headers["www-authenticate"] == "Bearer"
    assert json.loads(resposta.body) == {"detail": "Token inválido ou expirado"}


def test_muitas_tentativas_retorna_429_com_retry_after():
    erro = MuitasTentativasError(headers={"Retry-After": "60"})

    assert erro.status_code == 429
    assert erro.detail == "Muitas tentativas; tente novamente mais tarde"

    resposta = tratar_app_error(_criar_request("POST", "/auth/entrar"), erro)

    assert resposta.status_code == 429
    assert resposta.headers["retry-after"] == "60"
    assert json.loads(resposta.body) == {
        "detail": "Muitas tentativas; tente novamente mais tarde"
    }


def test_handler_validacao_oculta_input_de_campos_sensiveis():
    erro = RequestValidationError(
        [
            {
                "type": "too_short",
                "loc": ("body", "senha"),
                "msg": "Senha muito curta",
                "input": "senha-secreta-curta",
                "ctx": {"min_length": 8},
            },
            {
                "type": "missing",
                "loc": ("body", "refresh_token"),
                "msg": "Campo obrigatório",
                "input": "refresh-secreto",
            },
            {
                "type": "string_type",
                "loc": ("body", "titulo"),
                "msg": "Texto inválido",
                "input": 123,
            },
        ]
    )

    resposta = tratar_request_validation_error(_criar_request("POST", "/auth"), erro)
    corpo = json.loads(resposta.body)

    assert resposta.status_code == 422
    assert "senha-secreta-curta" not in json.dumps(corpo)
    assert "refresh-secreto" not in json.dumps(corpo)
    assert corpo["detail"][0]["msg"] == "Senha muito curta"
    assert "input" not in corpo["detail"][0]
    assert "input" not in corpo["detail"][1]
    assert corpo["detail"][2]["input"] == 123


def test_handler_validacao_oculta_input_de_corpo_de_autenticacao():
    erro = RequestValidationError(
        [
            {
                "type": "model_attributes_type",
                "loc": ("body",),
                "msg": "Corpo deve ser um objeto",
                "input": "segredo-super-secreto",
            }
        ]
    )

    resposta = tratar_request_validation_error(
        _criar_request("POST", "/auth/entrar"),
        erro,
    )
    corpo = json.loads(resposta.body)

    assert resposta.status_code == 422
    assert "input" not in corpo["detail"][0]
    assert "segredo-super-secreto" not in resposta.body.decode()


def test_handler_validacao_preserva_input_de_corpo_fora_de_autenticacao():
    erro = RequestValidationError(
        [
            {
                "type": "model_attributes_type",
                "loc": ("body",),
                "msg": "Corpo deve ser um objeto",
                "input": "valor-de-tarefa",
            }
        ]
    )

    resposta = tratar_request_validation_error(
        _criar_request("POST", "/tarefas"),
        erro,
    )
    corpo = json.loads(resposta.body)

    assert corpo["detail"][0]["input"] == "valor-de-tarefa"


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
    assert "detalhe interno sensível" not in caplog.text
    assert any(registro.levelno == logging.ERROR for registro in caplog.records)


def test_register_exception_handlers_registra_handlers_globais():
    aplicacao = FastAPI()

    register_exception_handlers(aplicacao)

    assert aplicacao.exception_handlers[AppError] is tratar_app_error
    assert (
        aplicacao.exception_handlers[RequestValidationError]
        is tratar_request_validation_error
    )
    assert aplicacao.exception_handlers[Exception] is tratar_erro_nao_tratado
