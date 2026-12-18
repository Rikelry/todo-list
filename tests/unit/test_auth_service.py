"""Testes unitários das regras de autenticação com repositórios falsos."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import ClassVar

import pytest
from app.core.config import get_settings
from app.core.exceptions import (
    CredenciaisInvalidasError,
    RefreshTokenInvalidoError,
    UsuarioJaCadastradoError,
)
from app.core.security import (
    criar_refresh_token,
    gerar_hash_refresh_token,
    verificar_senha_sync,
)
from app.database.models import RefreshTokenModel, UsuarioModel
from app.schemas.auth import LoginRequest
from app.schemas.usuario import UsuarioCreate
from app.services import auth as auth_service
from sqlalchemy.exc import IntegrityError

pytestmark = pytest.mark.unit

_SECRET_TESTE = "chave-secreta-de-teste-com-mais-de-32-caracteres"


class _TransacaoFalsa:
    """Context manager que simula commit/rollback na sessão falsa."""

    def __init__(self, sessao: _SessaoFalsa) -> None:
        self._sessao = sessao

    async def __aenter__(self) -> _TransacaoFalsa:
        self._sessao.transacoes_abertas += 1
        self._sessao.transacao_ativa = True
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> bool:
        self._sessao.transacao_ativa = False
        if exc_type is None:
            self._sessao.commits += 1
        else:
            self._sessao.rollbacks += 1
        return False


class _SessaoFalsa:
    """Sessão falsa que registra transações."""

    def __init__(self) -> None:
        self.transacoes_abertas = 0
        self.transacao_ativa = False
        self.commits = 0
        self.rollbacks = 0

    def begin(self) -> _TransacaoFalsa:
        return _TransacaoFalsa(self)


class _UsuarioRepositorioFalso:
    """Repositório de usuários em memória."""

    usuarios: ClassVar[dict[str, UsuarioModel]] = {}
    falhar_criacao_com_integridade: ClassVar[bool] = False

    def __init__(self, _sessao) -> None:
        pass

    async def buscar_por_email(self, email: str) -> UsuarioModel | None:
        return self.usuarios.get(email)

    async def buscar_por_id(self, usuario_id: int) -> UsuarioModel | None:
        for usuario in self.usuarios.values():
            if usuario.id == usuario_id:
                return usuario
        return None

    async def criar(self, usuario: UsuarioModel) -> UsuarioModel:
        if self.falhar_criacao_com_integridade:
            raise IntegrityError("insert", {}, Exception("duplicado"))
        usuario.id = len(self.usuarios) + 1
        self.usuarios[usuario.email] = usuario
        return usuario


class _RefreshTokenRepositorioFalso:
    """Repositório de Refresh Tokens em memória."""

    registros: ClassVar[list[RefreshTokenModel]] = []
    por_hash: ClassVar[dict[str, RefreshTokenModel]] = {}
    revogou_todos: ClassVar[list[int]] = []

    def __init__(self, _sessao) -> None:
        pass

    async def criar(self, token: RefreshTokenModel) -> RefreshTokenModel:
        self.registros.append(token)
        self.por_hash[token.token_hash] = token
        return token

    async def buscar_por_hash(
        self,
        token_hash: str,
        *,
        para_atualizacao: bool = False,
    ) -> RefreshTokenModel | None:
        return self.por_hash.get(token_hash)

    async def revogar(self, token: RefreshTokenModel, *, quando=None):
        if token.revogado_em is None:
            token.revogado_em = quando or datetime.now(UTC)
        return token

    async def revogar_todos_do_usuario(self, usuario_id: int, *, quando=None) -> int:
        self.revogou_todos.append(usuario_id)
        total = 0
        for registro in self.registros:
            if registro.usuario_id == usuario_id and registro.revogado_em is None:
                registro.revogado_em = quando or datetime.now(UTC)
                total += 1
        return total


@pytest.fixture(autouse=True)
def ambiente_auth(monkeypatch):
    """Configura JWT e limpa caches/repositórios falsos entre testes."""
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://usuario:senha@localhost:5432/banco"
    )
    monkeypatch.setenv("SECRET_KEY", _SECRET_TESTE)
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    monkeypatch.setenv("REFRESH_TOKEN_EXPIRE_DAYS", "7")
    get_settings.cache_clear()
    _UsuarioRepositorioFalso.usuarios = {}
    _UsuarioRepositorioFalso.falhar_criacao_com_integridade = False
    _RefreshTokenRepositorioFalso.registros = []
    _RefreshTokenRepositorioFalso.por_hash = {}
    _RefreshTokenRepositorioFalso.revogou_todos = []
    yield
    get_settings.cache_clear()


@pytest.fixture
def repositorios_falsos(monkeypatch):
    """Injeta os repositórios falsos no service de autenticação."""
    monkeypatch.setattr(auth_service, "UsuarioRepository", _UsuarioRepositorioFalso)
    monkeypatch.setattr(
        auth_service,
        "RefreshTokenRepository",
        _RefreshTokenRepositorioFalso,
    )
    return _UsuarioRepositorioFalso, _RefreshTokenRepositorioFalso


async def _registrar_usuario(email: str = "usuario@exemplo.com") -> UsuarioModel:
    return UsuarioModel(
        id=1,
        email=email,
        senha_hash="hash-argon2",
        ativo=True,
        data_criacao=datetime.now(UTC),
        data_atualizacao=datetime.now(UTC),
    )


async def test_registrar_usuario_normaliza_email_e_persiste_hash(
    monkeypatch,
    repositorios_falsos,
):
    recebido: dict[str, str] = {}

    async def hash_falso(senha: str) -> str:
        recebido["senha"] = senha
        return "hash-argon2-gerado"

    monkeypatch.setattr(auth_service, "gerar_hash_senha", hash_falso)
    sessao = _SessaoFalsa()

    usuario = await auth_service.registrar_usuario(
        sessao,
        UsuarioCreate(email="Usuario@Exemplo.COM", senha="senha-segura-123"),
    )

    assert recebido["senha"] == "senha-segura-123"
    assert usuario.email == "usuario@exemplo.com"
    assert not hasattr(usuario, "senha_hash")
    persistido = _UsuarioRepositorioFalso.usuarios["usuario@exemplo.com"]
    assert persistido.senha_hash == "hash-argon2-gerado"
    assert persistido.ativo is True
    assert sessao.commits == 1


async def test_registrar_usuario_rejeita_email_duplicado(
    monkeypatch,
    repositorios_falsos,
):
    async def hash_falso(senha: str) -> str:
        return "hash-argon2-gerado"

    monkeypatch.setattr(auth_service, "gerar_hash_senha", hash_falso)
    _UsuarioRepositorioFalso.usuarios[
        "usuario@exemplo.com"
    ] = await _registrar_usuario()
    sessao = _SessaoFalsa()

    with pytest.raises(UsuarioJaCadastradoError):
        await auth_service.registrar_usuario(
            sessao,
            UsuarioCreate(email="usuario@exemplo.com", senha="senha-segura-123"),
        )

    assert len(_UsuarioRepositorioFalso.usuarios) == 1
    assert sessao.rollbacks == 1


async def test_registrar_usuario_converte_integrity_error_em_conflito(
    monkeypatch,
    repositorios_falsos,
):
    async def hash_falso(senha: str) -> str:
        return "hash-argon2-gerado"

    monkeypatch.setattr(auth_service, "gerar_hash_senha", hash_falso)
    _UsuarioRepositorioFalso.falhar_criacao_com_integridade = True
    sessao = _SessaoFalsa()

    with pytest.raises(UsuarioJaCadastradoError):
        await auth_service.registrar_usuario(
            sessao,
            UsuarioCreate(email="usuario@exemplo.com", senha="senha-segura-123"),
        )

    assert sessao.rollbacks == 1


async def test_autenticar_rejeita_credenciais_inexistentes_com_mensagem_generica(
    repositorios_falsos,
):
    sessao = _SessaoFalsa()

    with pytest.raises(CredenciaisInvalidasError) as exc_info:
        await auth_service.autenticar_usuario(
            sessao,
            LoginRequest(email="naoexiste@exemplo.com", senha="senha-segura-123"),
        )

    assert exc_info.value.detail == "Credenciais inválidas"
    assert sessao.commits == 1


async def test_autenticar_rejeita_usuario_inativo(monkeypatch, repositorios_falsos):
    usuario = await _registrar_usuario()
    usuario.ativo = False
    _UsuarioRepositorioFalso.usuarios[usuario.email] = usuario
    sessao = _SessaoFalsa()

    with pytest.raises(CredenciaisInvalidasError):
        await auth_service.autenticar_usuario(
            sessao,
            LoginRequest(email=usuario.email, senha="senha-segura-123"),
        )


def test_hash_dummy_e_um_argon2_valido():
    assert auth_service._HASH_SENHA_DUMMY.startswith("$argon2id$")
    assert (
        verificar_senha_sync("qualquer-senha", auth_service._HASH_SENHA_DUMMY) is False
    )


async def test_autenticar_executa_verificacao_para_usuario_inexistente(
    monkeypatch,
    repositorios_falsos,
):
    chamadas: list[tuple[str, str]] = []

    async def verificar(senha: str, senha_hash: str) -> bool:
        chamadas.append((senha, senha_hash))
        return False

    monkeypatch.setattr(auth_service, "verificar_senha", verificar)
    sessao = _SessaoFalsa()

    with pytest.raises(CredenciaisInvalidasError):
        await auth_service.autenticar_usuario(
            sessao,
            LoginRequest(
                email="naoexiste@exemplo.com",
                senha="senha-segura-123",
            ),
        )

    assert chamadas == [("senha-segura-123", auth_service._HASH_SENHA_DUMMY)]


async def test_autenticar_executa_verificacao_para_usuario_inativo(
    monkeypatch,
    repositorios_falsos,
):
    usuario = await _registrar_usuario()
    usuario.ativo = False
    _UsuarioRepositorioFalso.usuarios[usuario.email] = usuario
    chamadas: list[tuple[str, str]] = []

    async def verificar(senha: str, senha_hash: str) -> bool:
        chamadas.append((senha, senha_hash))
        return True

    monkeypatch.setattr(auth_service, "verificar_senha", verificar)
    sessao = _SessaoFalsa()

    with pytest.raises(CredenciaisInvalidasError):
        await auth_service.autenticar_usuario(
            sessao,
            LoginRequest(email=usuario.email, senha="senha-segura-123"),
        )

    assert chamadas == [("senha-segura-123", usuario.senha_hash)]


async def test_autenticar_rejeita_senha_incorreta(monkeypatch, repositorios_falsos):
    usuario = await _registrar_usuario()
    _UsuarioRepositorioFalso.usuarios[usuario.email] = usuario

    async def senha_invalida(_senha: str, _hash: str) -> bool:
        return False

    monkeypatch.setattr(auth_service, "verificar_senha", senha_invalida)
    sessao = _SessaoFalsa()

    with pytest.raises(CredenciaisInvalidasError):
        await auth_service.autenticar_usuario(
            sessao,
            LoginRequest(email=usuario.email, senha="senha-errada-123"),
        )

    assert _RefreshTokenRepositorioFalso.registros == []


async def test_autenticar_emite_tokens_e_persiste_somente_hash(
    monkeypatch,
    repositorios_falsos,
):
    usuario = await _registrar_usuario()
    _UsuarioRepositorioFalso.usuarios[usuario.email] = usuario

    async def senha_valida(_senha: str, _hash: str) -> bool:
        return True

    monkeypatch.setattr(auth_service, "verificar_senha", senha_valida)
    sessao = _SessaoFalsa()

    resposta = await auth_service.autenticar_usuario(
        sessao,
        LoginRequest(email=usuario.email, senha="senha-segura-123"),
    )

    assert resposta.token_type == "bearer"
    assert resposta.access_token != resposta.refresh_token
    assert len(_RefreshTokenRepositorioFalso.registros) == 1
    registro = _RefreshTokenRepositorioFalso.registros[0]
    assert registro.usuario_id == usuario.id
    assert registro.token_hash == gerar_hash_refresh_token(resposta.refresh_token)
    assert (
        registro.token_hash
        == sha256(resposta.refresh_token.encode("utf-8")).hexdigest()
    )
    assert resposta.refresh_token not in registro.token_hash
    assert sessao.commits == 2


async def test_renovar_tokens_rotaciona_registro_ativo(repositorios_falsos):
    usuario = await _registrar_usuario()
    _UsuarioRepositorioFalso.usuarios[usuario.email] = usuario
    token = criar_refresh_token(usuario.id)
    registro = RefreshTokenModel(
        id=1,
        usuario_id=usuario.id,
        token_hash=gerar_hash_refresh_token(token),
        data_expiracao=datetime.now(UTC) + timedelta(days=7),
        data_criacao=datetime.now(UTC),
    )
    _RefreshTokenRepositorioFalso.registros.append(registro)
    _RefreshTokenRepositorioFalso.por_hash[registro.token_hash] = registro
    sessao = _SessaoFalsa()

    resposta = await auth_service.renovar_tokens(sessao, token)

    assert resposta.access_token != resposta.refresh_token
    assert registro.revogado_em is not None
    assert len(_RefreshTokenRepositorioFalso.registros) == 2
    novo = _RefreshTokenRepositorioFalso.registros[1]
    assert novo.usuario_id == usuario.id
    assert novo.token_hash == gerar_hash_refresh_token(resposta.refresh_token)
    assert sessao.commits == 1
    assert sessao.rollbacks == 0


async def test_renovar_tokens_expirado_rejeita_sem_criar_novo(repositorios_falsos):
    usuario = await _registrar_usuario()
    _UsuarioRepositorioFalso.usuarios[usuario.email] = usuario
    token = criar_refresh_token(usuario.id)
    registro = RefreshTokenModel(
        id=1,
        usuario_id=usuario.id,
        token_hash=gerar_hash_refresh_token(token),
        data_expiracao=datetime.now(UTC) - timedelta(seconds=1),
        data_criacao=datetime.now(UTC) - timedelta(days=7),
    )
    _RefreshTokenRepositorioFalso.registros.append(registro)
    _RefreshTokenRepositorioFalso.por_hash[registro.token_hash] = registro
    sessao = _SessaoFalsa()

    with pytest.raises(RefreshTokenInvalidoError):
        await auth_service.renovar_tokens(sessao, token)

    assert len(_RefreshTokenRepositorioFalso.registros) == 1
    assert registro.revogado_em is None
    assert sessao.rollbacks == 1


async def test_renovar_token_revogado_revoga_todos_e_commita_antes_do_401(
    repositorios_falsos,
):
    usuario = await _registrar_usuario()
    _UsuarioRepositorioFalso.usuarios[usuario.email] = usuario
    token = criar_refresh_token(usuario.id)
    registro = RefreshTokenModel(
        id=1,
        usuario_id=usuario.id,
        token_hash=gerar_hash_refresh_token(token),
        data_expiracao=datetime.now(UTC) + timedelta(days=7),
        revogado_em=datetime.now(UTC) - timedelta(minutes=1),
        data_criacao=datetime.now(UTC) - timedelta(days=1),
    )
    outro_ativo = RefreshTokenModel(
        id=2,
        usuario_id=usuario.id,
        token_hash="hash-de-outro-token-ativo",
        data_expiracao=datetime.now(UTC) + timedelta(days=7),
        data_criacao=datetime.now(UTC),
    )
    _RefreshTokenRepositorioFalso.registros.extend([registro, outro_ativo])
    _RefreshTokenRepositorioFalso.por_hash[registro.token_hash] = registro
    sessao = _SessaoFalsa()

    with pytest.raises(RefreshTokenInvalidoError):
        await auth_service.renovar_tokens(sessao, token)

    assert _RefreshTokenRepositorioFalso.revogou_todos == [usuario.id]
    assert outro_ativo.revogado_em is not None
    assert sessao.commits == 1
    assert sessao.rollbacks == 0
    assert len(_RefreshTokenRepositorioFalso.registros) == 2


async def test_renovar_token_invalido_rejeita_sem_abrir_transacao(
    repositorios_falsos,
):
    sessao = _SessaoFalsa()

    with pytest.raises(RefreshTokenInvalidoError):
        await auth_service.renovar_tokens(sessao, "token-malformado")

    assert sessao.transacoes_abertas == 0


async def test_renovar_rejeita_token_de_outro_usuario(repositorios_falsos):
    usuario = await _registrar_usuario()
    _UsuarioRepositorioFalso.usuarios[usuario.email] = usuario
    token = criar_refresh_token(999)
    registro = RefreshTokenModel(
        id=1,
        usuario_id=usuario.id,
        token_hash=gerar_hash_refresh_token(token),
        data_expiracao=datetime.now(UTC) + timedelta(days=7),
        data_criacao=datetime.now(UTC),
    )
    _RefreshTokenRepositorioFalso.registros.append(registro)
    _RefreshTokenRepositorioFalso.por_hash[registro.token_hash] = registro
    sessao = _SessaoFalsa()

    with pytest.raises(RefreshTokenInvalidoError):
        await auth_service.renovar_tokens(sessao, token)

    assert registro.revogado_em is None
    assert sessao.rollbacks == 1


async def test_encerrar_sessao_revoga_refresh_token_do_usuario(
    repositorios_falsos,
):
    usuario = await _registrar_usuario()
    _UsuarioRepositorioFalso.usuarios[usuario.email] = usuario
    token = criar_refresh_token(usuario.id)
    registro = RefreshTokenModel(
        id=1,
        usuario_id=usuario.id,
        token_hash=gerar_hash_refresh_token(token),
        data_expiracao=datetime.now(UTC) + timedelta(days=7),
        data_criacao=datetime.now(UTC),
    )
    _RefreshTokenRepositorioFalso.registros.append(registro)
    _RefreshTokenRepositorioFalso.por_hash[registro.token_hash] = registro
    sessao = _SessaoFalsa()

    await auth_service.encerrar_sessao(sessao, usuario.id, token)

    assert registro.revogado_em is not None
    assert sessao.commits == 1


async def test_encerrar_sessao_rejeita_token_de_outro_usuario(repositorios_falsos):
    usuario = await _registrar_usuario()
    _UsuarioRepositorioFalso.usuarios[usuario.email] = usuario
    token = criar_refresh_token(usuario.id)
    registro = RefreshTokenModel(
        id=1,
        usuario_id=usuario.id,
        token_hash=gerar_hash_refresh_token(token),
        data_expiracao=datetime.now(UTC) + timedelta(days=7),
        data_criacao=datetime.now(UTC),
    )
    _RefreshTokenRepositorioFalso.registros.append(registro)
    _RefreshTokenRepositorioFalso.por_hash[registro.token_hash] = registro
    sessao = _SessaoFalsa()

    with pytest.raises(RefreshTokenInvalidoError):
        await auth_service.encerrar_sessao(sessao, usuario.id + 1, token)

    assert registro.revogado_em is None
    assert sessao.transacoes_abertas == 0


async def test_encerrar_sessao_token_inexistente_gera_rollback(repositorios_falsos):
    usuario = await _registrar_usuario()
    _UsuarioRepositorioFalso.usuarios[usuario.email] = usuario
    token = criar_refresh_token(usuario.id)
    sessao = _SessaoFalsa()

    with pytest.raises(RefreshTokenInvalidoError):
        await auth_service.encerrar_sessao(sessao, usuario.id, token)

    assert sessao.rollbacks == 1
