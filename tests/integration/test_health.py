"""Testes de integração de healthcheck, rota raiz e contrato OpenAPI."""

import pytest
from app.api.deps import obter_sessao
from app.core.config import get_settings
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

pytestmark = pytest.mark.integration


class _SessaoIndisponivel:
    """Sessão falsa que simula falha de conexão com o banco."""

    async def execute(self, *args, **kwargs):
        raise SQLAlchemyError("banco indisponível")


def test_health_retorna_status_ok(client):
    resposta = client.get("/health")

    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok"}


def test_ready_retorna_status_ready(client):
    resposta = client.get("/ready")

    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ready"}


def test_ready_retorna_503_quando_banco_indisponivel(aplicacao_teste):
    async def obter_sessao_indisponivel():
        yield _SessaoIndisponivel()

    aplicacao_teste.dependency_overrides[obter_sessao] = obter_sessao_indisponivel
    try:
        with TestClient(aplicacao_teste) as cliente:
            resposta = cliente.get("/ready")
    finally:
        aplicacao_teste.dependency_overrides.pop(obter_sessao, None)

    assert resposta.status_code == 503
    assert resposta.json() == {"status": "unavailable"}


def test_documentacao_desabilitada_em_producao(monkeypatch, aplicacao_teste):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv(
        "SECRET_KEY",
        "chave-de-producao-com-mais-de-32-caracteres",
    )
    get_settings.cache_clear()
    try:
        with TestClient(aplicacao_teste) as cliente:
            assert cliente.get("/docs").status_code == 404
            assert cliente.get("/redoc").status_code == 404
            assert cliente.get("/openapi.json").status_code == 404
            assert cliente.get("/health").status_code == 200
    finally:
        get_settings.cache_clear()


def test_docs_enabled_reativa_documentacao_em_producao(
    monkeypatch,
    aplicacao_teste,
):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv(
        "SECRET_KEY",
        "chave-de-producao-com-mais-de-32-caracteres",
    )
    monkeypatch.setenv("DOCS_ENABLED", "true")
    get_settings.cache_clear()
    try:
        with TestClient(aplicacao_teste) as cliente:
            assert cliente.get("/docs").status_code == 200
            assert cliente.get("/openapi.json").status_code == 200
    finally:
        get_settings.cache_clear()


def test_rota_raiz_mantem_mensagem_de_boas_vindas(client):
    resposta = client.get("/")

    assert resposta.status_code == 200
    assert resposta.json() == {"message": "Bem-vindo à To-Do List API!"}


def test_openapi_documenta_patch_health_e_total_paginas(client):
    resposta = client.get("/openapi.json")

    assert resposta.status_code == 200
    openapi = resposta.json()
    caminhos = openapi["paths"]

    assert "/health" in caminhos
    assert "get" in caminhos["/health"]
    assert "/ready" in caminhos
    assert "get" in caminhos["/ready"]
    assert "503" in caminhos["/ready"]["get"]["responses"]
    assert "/tarefas/{tarefa_id}" in caminhos
    assert "patch" in caminhos["/tarefas/{tarefa_id}"]
    assert "put" in caminhos["/tarefas/{tarefa_id}"]

    resposta_listagem = openapi["components"]["schemas"]["TarefaListResponse"]
    assert "total_paginas" in resposta_listagem["properties"]
    assert "total_paginas" in resposta_listagem["required"]


def test_openapi_documenta_rotas_de_autenticacao(client):
    resposta = client.get("/openapi.json")

    assert resposta.status_code == 200
    caminhos = resposta.json()["paths"]

    for rota in (
        "/auth/registrar",
        "/auth/entrar",
        "/auth/renovar",
        "/auth/sair",
    ):
        assert rota in caminhos
        assert caminhos[rota]

    esquemas = resposta.json()["components"]["securitySchemes"]
    assert "BearerAuth" in esquemas

    for operacao in (
        caminhos["/tarefas"]["get"],
        caminhos["/tarefas/{tarefa_id}"]["get"],
        caminhos["/tarefas/{tarefa_id}"]["put"],
        caminhos["/tarefas/{tarefa_id}"]["patch"],
        caminhos["/tarefas/{tarefa_id}"]["delete"],
    ):
        assert "security" in operacao
        assert operacao["security"] == [{"BearerAuth": []}]

    # Rotas públicas de autenticação não exigem autenticação.
    for rota in ("/auth/registrar", "/auth/entrar", "/auth/renovar"):
        assert "security" not in caminhos[rota]
