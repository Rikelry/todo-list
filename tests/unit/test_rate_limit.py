"""Testes unitários do limitador de tentativas em memória."""

import pytest
from app.core.rate_limit import LimitadorTentativas

pytestmark = pytest.mark.unit


class _RelogioFalso:
    """Relógio monotonico controlável para testes determinísticos."""

    def __init__(self, instante: float = 100.0) -> None:
        self.instante = instante

    def __call__(self) -> float:
        return self.instante


async def test_permite_ate_o_limite_e_bloqueia_com_espera():
    relogio = _RelogioFalso()
    limitador = LimitadorTentativas(
        max_tentativas=2,
        janela_segundos=60,
        relogio=relogio,
    )

    assert await limitador.verificar("ip:/auth/entrar") is None
    assert await limitador.verificar("ip:/auth/entrar") is None

    espera = await limitador.verificar("ip:/auth/entrar")

    assert espera == 60


async def test_libera_apos_a_janela():
    relogio = _RelogioFalso()
    limitador = LimitadorTentativas(
        max_tentativas=1,
        janela_segundos=60,
        relogio=relogio,
    )
    assert await limitador.verificar("chave") is None
    assert await limitador.verificar("chave") is not None

    relogio.instante += 60

    assert await limitador.verificar("chave") is None


async def test_espera_diminui_com_o_tempo_decorrido():
    relogio = _RelogioFalso()
    limitador = LimitadorTentativas(
        max_tentativas=1,
        janela_segundos=60,
        relogio=relogio,
    )
    assert await limitador.verificar("chave") is None
    relogio.instante += 10

    assert await limitador.verificar("chave") == 50


async def test_chaves_diferentes_sao_independentes():
    limitador = LimitadorTentativas(
        max_tentativas=1,
        janela_segundos=60,
        relogio=_RelogioFalso(),
    )
    assert await limitador.verificar("ip:/auth/entrar") is None
    assert await limitador.verificar("ip:/auth/entrar") is not None

    assert await limitador.verificar("ip:/auth/registrar") is None


async def test_limpar_zera_estado():
    limitador = LimitadorTentativas(
        max_tentativas=1,
        janela_segundos=60,
        relogio=_RelogioFalso(),
    )
    assert await limitador.verificar("chave") is None
    assert await limitador.verificar("chave") is not None

    limitador.limpar()

    assert await limitador.verificar("chave") is None
