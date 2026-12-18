"""Testes unitários da dependência de sessão assíncrona."""

from collections.abc import AsyncGenerator

import pytest
from app.api import deps

pytestmark = pytest.mark.unit


class _SessaoFalsa:
    """Sessão falsa que registra rollback e fechamento pelo contexto."""

    def __init__(self, com_transacao: bool = True) -> None:
        self.rollbacks = 0
        self.fechada = False
        self._com_transacao = com_transacao

    def in_transaction(self) -> bool:
        return self._com_transacao

    async def rollback(self) -> None:
        self.rollbacks += 1


class _ContextoFabricaFalsa:
    """Context manager assíncrono que entrega uma sessão falsa."""

    def __init__(self, sessao: _SessaoFalsa) -> None:
        self._sessao = sessao

    async def __aenter__(self) -> _SessaoFalsa:
        return self._sessao

    async def __aexit__(self, exc_type, exc, traceback) -> bool:
        self._sessao.fechada = True
        return False


class _FabricaFalsa:
    """Fábrica que cria uma sessão falsa distinta por chamada."""

    def __init__(self, com_transacao: bool = True) -> None:
        self.sessoes: list[_SessaoFalsa] = []
        self._com_transacao = com_transacao

    def __call__(self) -> _ContextoFabricaFalsa:
        sessao = _SessaoFalsa(com_transacao=self._com_transacao)
        self.sessoes.append(sessao)
        return _ContextoFabricaFalsa(sessao)


async def test_obter_sessao_cria_sessoes_distintas_e_fecha_ao_final(monkeypatch):
    fabrica = _FabricaFalsa()
    monkeypatch.setattr(deps, "get_session_factory", lambda: fabrica)

    gerador_um = deps.obter_sessao()
    sessao_um = await anext(gerador_um)

    gerador_dois = deps.obter_sessao()
    sessao_dois = await anext(gerador_dois)

    assert sessao_um is not sessao_dois
    assert len(fabrica.sessoes) == 2

    await gerador_um.aclose()
    await gerador_dois.aclose()

    assert sessao_um.fechada is True
    assert sessao_dois.fechada is True


async def test_obter_sessao_faz_rollback_e_fecha_em_excecao(monkeypatch):
    fabrica = _FabricaFalsa()
    monkeypatch.setattr(deps, "get_session_factory", lambda: fabrica)

    gerador: AsyncGenerator = deps.obter_sessao()
    sessao = await anext(gerador)

    with pytest.raises(RuntimeError, match="falha simulada"):
        await gerador.athrow(RuntimeError("falha simulada"))

    assert sessao.rollbacks == 1
    assert sessao.fechada is True


async def test_obter_sessao_nao_faz_rollback_sem_transacao_ativa(monkeypatch):
    fabrica = _FabricaFalsa(com_transacao=False)
    monkeypatch.setattr(deps, "get_session_factory", lambda: fabrica)

    gerador: AsyncGenerator = deps.obter_sessao()
    sessao = await anext(gerador)

    with pytest.raises(RuntimeError, match="falha simulada"):
        await gerador.athrow(RuntimeError("falha simulada"))

    assert sessao.rollbacks == 0
    assert sessao.fechada is True
