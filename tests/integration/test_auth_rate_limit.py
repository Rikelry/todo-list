"""Testes de integração do rate limiting de autenticação."""

import pytest
from app.core.config import get_settings
from app.core.rate_limit import get_limitador
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration


def _configurar_rate_limit(
    monkeypatch,
    *,
    habilitado: str,
    tentativas: str,
) -> None:
    monkeypatch.setenv("AUTH_RATE_LIMIT_ENABLED", habilitado)
    monkeypatch.setenv("AUTH_RATE_LIMIT_ATTEMPTS", tentativas)
    monkeypatch.setenv("AUTH_RATE_LIMIT_WINDOW_SECONDS", "60")
    get_settings.cache_clear()
    get_limitador.cache_clear()


def _limpar_caches() -> None:
    get_settings.cache_clear()
    get_limitador.cache_clear()


def test_rate_limit_bloqueia_apos_o_limite(monkeypatch, aplicacao_teste):
    _configurar_rate_limit(
        monkeypatch,
        habilitado="true",
        tentativas="2",
    )
    try:
        with TestClient(aplicacao_teste) as cliente:
            for _ in range(2):
                resposta = cliente.post(
                    "/auth/renovar",
                    json={"refresh_token": "token-invalido"},
                )
                assert resposta.status_code == 401

            bloqueada = cliente.post(
                "/auth/renovar",
                json={"refresh_token": "token-invalido"},
            )

            assert bloqueada.status_code == 429
            assert int(bloqueada.headers["retry-after"]) >= 1
            assert bloqueada.json() == {
                "detail": "Muitas tentativas; tente novamente mais tarde"
            }
    finally:
        _limpar_caches()


def test_rate_limit_nao_bloqueia_rotas_diferentes(monkeypatch, aplicacao_teste):
    _configurar_rate_limit(
        monkeypatch,
        habilitado="true",
        tentativas="1",
    )
    try:
        with TestClient(aplicacao_teste) as cliente:
            primeira = cliente.post(
                "/auth/renovar",
                json={"refresh_token": "token-invalido"},
            )
            bloqueada = cliente.post(
                "/auth/renovar",
                json={"refresh_token": "token-invalido"},
            )
            outra_rota = cliente.post(
                "/auth/registrar",
                json={
                    "email": "rate.limit@exemplo.com",
                    "senha": "senha-segura-123",
                },
            )

            assert primeira.status_code == 401
            assert bloqueada.status_code == 429
            assert outra_rota.status_code == 201
    finally:
        _limpar_caches()


def test_rate_limit_desabilitado_nao_bloqueia(monkeypatch, aplicacao_teste):
    _configurar_rate_limit(
        monkeypatch,
        habilitado="false",
        tentativas="1",
    )
    try:
        with TestClient(aplicacao_teste) as cliente:
            for _ in range(2):
                resposta = cliente.post(
                    "/auth/renovar",
                    json={"refresh_token": "token-invalido"},
                )
                assert resposta.status_code == 401
    finally:
        _limpar_caches()
