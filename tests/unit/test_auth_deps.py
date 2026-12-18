"""Testes unitários da dependência de usuário autenticado (Bearer)."""

from types import SimpleNamespace

import pytest
from app.api import deps
from app.core.exceptions import NaoAutenticadoError, TokenInvalidoError
from app.core.security import TokenDecodificado
from fastapi.security import HTTPAuthorizationCredentials

pytestmark = pytest.mark.unit


class _TransacaoFalsa:
    """Context manager que registra abertura e encerramento da transação."""

    def __init__(self, sessao: _SessaoFalsa) -> None:
        self._sessao = sessao

    async def __aenter__(self) -> _TransacaoFalsa:
        self._sessao.transacoes_abertas += 1
        self._sessao.transacao_ativa = True
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> bool:
        self._sessao.transacao_ativa = False
        return False


class _SessaoFalsa:
    """Sessão falsa que registra transações sem acessar banco."""

    def __init__(self) -> None:
        self.transacoes_abertas = 0
        self.transacao_ativa = False

    def begin(self) -> _TransacaoFalsa:
        return _TransacaoFalsa(self)


def _credenciais(token: str = "token-valido") -> HTTPAuthorizationCredentials:  # noqa: S107
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


def _usuario(ativo: bool = True):
    return SimpleNamespace(id=7, email="usuario@exemplo.com", ativo=ativo)


async def test_obter_usuario_atual_sem_credenciais_levanta_nao_autenticado():
    sessao = _SessaoFalsa()

    with pytest.raises(NaoAutenticadoError) as exc_info:
        await deps.obter_usuario_atual(None, sessao)

    assert exc_info.value.status_code == 401
    assert exc_info.value.headers == {"WWW-Authenticate": "Bearer"}
    assert sessao.transacoes_abertas == 0


async def test_obter_usuario_atual_rejeita_esquema_nao_bearer():
    sessao = _SessaoFalsa()
    credenciais = HTTPAuthorizationCredentials(
        scheme="Basic",
        credentials="token",
    )

    with pytest.raises(NaoAutenticadoError):
        await deps.obter_usuario_atual(credenciais, sessao)


async def test_obter_usuario_atual_rejeita_token_invalido_sem_abrir_transacao(
    monkeypatch,
):
    sessao = _SessaoFalsa()

    def decodificar_invalido(token: str, tipo: str) -> TokenDecodificado:
        raise TokenInvalidoError()

    monkeypatch.setattr(deps, "decodificar_token", decodificar_invalido)

    with pytest.raises(TokenInvalidoError):
        await deps.obter_usuario_atual(_credenciais(), sessao)

    assert sessao.transacoes_abertas == 0


async def test_obter_usuario_atual_valida_token_e_encerra_transacao(monkeypatch):
    sessao = _SessaoFalsa()
    usuario = _usuario()

    class _RepositorioFalso:
        def __init__(self, _sessao) -> None:
            pass

        async def buscar_por_id(self, usuario_id: int):
            assert usuario_id == 7
            return usuario

    monkeypatch.setattr(
        deps,
        "decodificar_token",
        lambda token, tipo: TokenDecodificado(usuario_id=7, jti="jti", tipo=tipo),
    )
    monkeypatch.setattr(deps, "UsuarioRepository", _RepositorioFalso)

    autenticado = await deps.obter_usuario_atual(_credenciais(), sessao)

    assert autenticado.id == 7
    assert autenticado.email == "usuario@exemplo.com"
    assert sessao.transacoes_abertas == 1
    assert sessao.transacao_ativa is False


async def test_obter_usuario_atual_rejeita_usuario_inexistente(monkeypatch):
    sessao = _SessaoFalsa()

    class _RepositorioFalso:
        def __init__(self, _sessao) -> None:
            pass

        async def buscar_por_id(self, usuario_id: int):
            return None

    monkeypatch.setattr(
        deps,
        "decodificar_token",
        lambda token, tipo: TokenDecodificado(usuario_id=7, jti="jti", tipo=tipo),
    )
    monkeypatch.setattr(deps, "UsuarioRepository", _RepositorioFalso)

    with pytest.raises(TokenInvalidoError):
        await deps.obter_usuario_atual(_credenciais(), sessao)


async def test_obter_usuario_atual_rejeita_usuario_inativo(monkeypatch):
    sessao = _SessaoFalsa()
    usuario = _usuario(ativo=False)

    class _RepositorioFalso:
        def __init__(self, _sessao) -> None:
            pass

        async def buscar_por_id(self, usuario_id: int):
            return usuario

    monkeypatch.setattr(
        deps,
        "decodificar_token",
        lambda token, tipo: TokenDecodificado(usuario_id=7, jti="jti", tipo=tipo),
    )
    monkeypatch.setattr(deps, "UsuarioRepository", _RepositorioFalso)

    with pytest.raises(TokenInvalidoError):
        await deps.obter_usuario_atual(_credenciais(), sessao)
