"""Testes de integração de cabeçalhos de segurança, CORS e cache."""

import pytest
from app.core.config import get_settings
from app.main import create_app
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration


def test_headers_de_seguranca_presentes_em_health(client_anonimo):
    resposta = client_anonimo.get("/health")

    assert resposta.status_code == 200
    assert resposta.headers["x-content-type-options"] == "nosniff"
    assert resposta.headers["x-frame-options"] == "DENY"
    assert resposta.headers["referrer-policy"] == "no-referrer"
    assert "geolocation=()" in resposta.headers["permissions-policy"]
    assert "strict-transport-security" not in resposta.headers


def test_respostas_de_autenticacao_nao_sao_cacheaveis(client_anonimo):
    resposta = client_anonimo.post(
        "/auth/renovar",
        json={"refresh_token": "token-invalido"},
    )
    invalida = client_anonimo.post(
        "/auth/renovar",
        json={"refresh_token": ""},
    )

    assert resposta.status_code == 401
    assert resposta.headers["cache-control"] == "no-store"
    assert resposta.headers["pragma"] == "no-cache"

    assert invalida.status_code == 422
    assert invalida.headers["cache-control"] == "no-store"
    assert invalida.headers["pragma"] == "no-cache"


def test_hsts_presente_em_producao(monkeypatch, aplicacao_teste):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv(
        "SECRET_KEY",
        "chave-de-producao-com-mais-de-32-caracteres",
    )
    get_settings.cache_clear()
    try:
        with TestClient(aplicacao_teste) as cliente:
            resposta = cliente.get("/health")
    finally:
        get_settings.cache_clear()

    assert resposta.status_code == 200
    assert (
        resposta.headers["strict-transport-security"]
        == "max-age=31536000; includeSubDomains"
    )


def test_cors_permite_origem_configurada(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "https://app.exemplo.com")
    get_settings.cache_clear()
    try:
        with TestClient(create_app()) as cliente:
            preflight = cliente.options(
                "/tarefas",
                headers={
                    "Origin": "https://app.exemplo.com",
                    "Access-Control-Request-Method": "GET",
                },
            )
            simples = cliente.get(
                "/health",
                headers={"Origin": "https://app.exemplo.com"},
            )
    finally:
        get_settings.cache_clear()

    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == "https://app.exemplo.com"
    assert "access-control-allow-credentials" not in preflight.headers
    assert simples.headers["access-control-allow-origin"] == ("https://app.exemplo.com")


def test_cors_rejeita_origem_nao_configurada(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "https://app.exemplo.com")
    get_settings.cache_clear()
    try:
        with TestClient(create_app()) as cliente:
            resposta = cliente.options(
                "/tarefas",
                headers={
                    "Origin": "https://malicioso.exemplo",
                    "Access-Control-Request-Method": "GET",
                },
            )
    finally:
        get_settings.cache_clear()

    assert resposta.status_code == 400
    assert "access-control-allow-origin" not in resposta.headers
