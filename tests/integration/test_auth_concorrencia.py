"""Testes de concorrência da rotação de Refresh Token."""

import asyncio

import pytest
from app.core.exceptions import RefreshTokenInvalidoError
from app.database.models import RefreshTokenModel
from app.services import auth as auth_service
from sqlalchemy import select

pytestmark = pytest.mark.integration

_EMAIL = "concorrente@exemplo.com"


async def _registrar_e_logar(client):
    """Cadastra o usuário e retorna o Refresh Token inicial."""
    client.post(
        "/auth/registrar",
        json={"email": _EMAIL, "senha": "senha-segura-123"},
    )
    login = client.post(
        "/auth/entrar",
        json={"email": _EMAIL, "senha": "senha-segura-123"},
    )
    assert login.status_code == 200
    return login.json()["refresh_token"]


async def test_renovacao_concorrente_deve_gerar_apenas_uma_resposta(
    client_anonimo,
    fabrica_sessoes_teste,
):
    refresh_token = await _registrar_e_logar(client_anonimo)

    async with (
        fabrica_sessoes_teste() as sessao_um,
        fabrica_sessoes_teste() as sessao_dois,
    ):
        resultados = await asyncio.gather(
            auth_service.renovar_tokens(sessao_um, refresh_token),
            auth_service.renovar_tokens(sessao_dois, refresh_token),
            return_exceptions=True,
        )

    respostas = [
        resultado
        for resultado in resultados
        if not isinstance(resultado, BaseException)
    ]
    erros = [
        resultado for resultado in resultados if isinstance(resultado, BaseException)
    ]

    assert len(respostas) == 1
    assert len(erros) == 1
    assert isinstance(erros[0], RefreshTokenInvalidoError)

    async with fabrica_sessoes_teste() as sessao:
        registros = (await sessao.execute(select(RefreshTokenModel))).scalars().all()
    assert len(registros) == 2
    for registro in registros:
        assert registro.revogado_em is not None


async def test_reutilizacao_do_refresh_revoga_todos_os_tokens_ativos(
    client_anonimo,
    fabrica_sessoes_teste,
):
    await _registrar_e_logar(client_anonimo)
    login = client_anonimo.post(
        "/auth/entrar",
        json={"email": _EMAIL, "senha": "senha-segura-123"},
    )
    primeiro = login.json()["refresh_token"]
    renovado = client_anonimo.post(
        "/auth/renovar",
        json={"refresh_token": primeiro},
    )
    assert renovado.status_code == 200
    assert "refresh_token" in renovado.json()

    resposta = client_anonimo.post(
        "/auth/renovar",
        json={"refresh_token": primeiro},
    )

    assert resposta.status_code == 401
    assert resposta.json() == {"detail": "Refresh Token inválido ou expirado"}
    assert resposta.headers["www-authenticate"] == "Bearer"

    async with fabrica_sessoes_teste() as sessao:
        registros = (await sessao.execute(select(RefreshTokenModel))).scalars().all()
    assert len(registros) == 3
    for registro in registros:
        assert registro.revogado_em is not None
