"""Fixtures compartilhadas dos testes unitários e de integração."""

import asyncio
import os
from collections.abc import AsyncGenerator, Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from app.api.deps import obter_sessao
from app.database.models import UsuarioModel
from app.main import app
from app.repositories.usuario import UsuarioRepository
from fastapi.testclient import TestClient
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

RAIZ_PROJETO = Path(__file__).resolve().parents[1]

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://todo:todo@localhost:5432/todo",
)
os.environ.setdefault(
    "SECRET_KEY",
    "chave-secreta-de-testes-com-mais-de-32-caracteres",
)
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
os.environ.setdefault("REFRESH_TOKEN_EXPIRE_DAYS", "7")
os.environ.setdefault("AUTH_RATE_LIMIT_ENABLED", "false")

_EMAIL_CLIENTE_PADRAO = "cliente.padrao@exemplo.com"
_SENHA_CLIENTE_PADRAO = "senha-padrao-segura-123"


def _obter_url_banco_teste() -> str:
    """Valida e retorna a URL do PostgreSQL exclusivo de testes.

    Returns:
        str: Conteúdo de ``TEST_DATABASE_URL``.

    Raises:
        RuntimeError: Quando a variável não existe, não usa o driver esperado,
            não aponta para um banco com sufixo ``_test`` ou coincide com o
            banco de desenvolvimento configurado em ``DATABASE_URL``.
    """
    url = os.getenv("TEST_DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError(
            "TEST_DATABASE_URL não definida. Suba o serviço de testes e "
            "exporte a URL do banco *_test antes de rodar os testes de "
            "integração."
        )

    if not url.startswith("postgresql+psycopg://"):
        raise RuntimeError(
            "TEST_DATABASE_URL deve usar o driver assíncrono postgresql+psycopg://"
        )

    url_teste = make_url(url)
    nome_banco = url_teste.database or ""
    if not nome_banco.endswith("_test"):
        raise RuntimeError(
            "TEST_DATABASE_URL deve apontar para um banco com sufixo _test "
            "para impedir operações destrutivas em dados de desenvolvimento."
        )

    url_desenvolvimento = os.getenv("DATABASE_URL", "").strip()
    if url_desenvolvimento:
        url_dev = make_url(url_desenvolvimento)
        if (url_dev.host, url_dev.port, url_dev.database) == (
            url_teste.host,
            url_teste.port,
            url_teste.database,
        ):
            raise RuntimeError(
                "TEST_DATABASE_URL não pode apontar para o mesmo banco de DATABASE_URL."
            )

    return url


def _config_alembic(url: str) -> Config:
    """Cria a configuração do Alembic apontando para a URL informada.

    Args:
        url: URL assíncrona do PostgreSQL.

    Returns:
        Config: Configuração pronta para comandos programáticos do Alembic.
    """
    config = Config(str(RAIZ_PROJETO / "alembic.ini"))
    config.set_main_option("script_location", str(RAIZ_PROJETO / "alembic"))
    config.set_main_option("sqlalchemy.url", url)
    return config


async def _recriar_schema_teste(engine: AsyncEngine) -> None:
    """Recria o schema público vazio no banco de testes validado.

    Args:
        engine: Engine assíncrona conectada ao banco de testes.
    """
    async with engine.begin() as conexao:
        await conexao.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        await conexao.execute(text("CREATE SCHEMA public"))


async def _truncar_tabelas(engine: AsyncEngine) -> None:
    """Limpa as tabelas da aplicação e reinicia as sequências.

    Args:
        engine: Engine assíncrona conectada ao banco de testes.
    """
    async with engine.begin() as conexao:
        await conexao.execute(
            text(
                "TRUNCATE TABLE refresh_tokens, tarefas, usuarios "
                "RESTART IDENTITY CASCADE"
            )
        )


@pytest.fixture(scope="session")
def preparar_banco_teste() -> Iterator[str]:
    """Recria o schema do banco de testes e aplica todas as migrações.

    O schema público é recriado vazio antes de ``upgrade head`` para que
    dados residuais de execuções antigas nunca interfiram nas migrações. A
    operação só ocorre após a validação de ``TEST_DATABASE_URL`` pela guarda
    ``_obter_url_banco_teste`` (sufixo ``_test`` e banco diferente do de
    desenvolvimento).

    Yields:
        str: URL validada do banco de testes.
    """
    url = _obter_url_banco_teste()
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        asyncio.run(_recriar_schema_teste(engine))
    finally:
        asyncio.run(engine.dispose())
    command.upgrade(_config_alembic(url), "head")
    yield url


@pytest.fixture(scope="session")
def engine_teste(preparar_banco_teste: str) -> Iterator[AsyncEngine]:
    """Cria uma engine assíncrona sem pool para o banco de testes.

    Yields:
        AsyncEngine: Engine configurada com ``NullPool`` para permitir uso
        seguro entre event loops distintos do Pytest assíncrono e do
        ``TestClient``.
    """
    engine = create_async_engine(preparar_banco_teste, poolclass=NullPool)
    yield engine
    asyncio.run(engine.dispose())


@pytest.fixture(scope="session")
def fabrica_sessoes_teste(
    engine_teste: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    """Retorna a fábrica de sessões vinculada ao banco de testes.

    Args:
        engine_teste: Engine do banco exclusivo de testes.

    Returns:
        async_sessionmaker[AsyncSession]: Fábrica de sessões independentes.
    """
    return async_sessionmaker(
        bind=engine_teste,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


@pytest.fixture(autouse=True)
def limpar_banco_teste(request: pytest.FixtureRequest) -> Iterator[None]:
    """Trunca as tabelas da aplicação antes de cada teste de integração.

    Testes unitários não acessam o banco e não disparam este procedimento.

    Args:
        request: Contexto do teste atual, usado para detectar o marker
            ``integration``.

    Yields:
        None: Controle durante a execução do teste.
    """
    if request.node.get_closest_marker("integration") is None:
        yield
        return

    engine = request.getfixturevalue("engine_teste")
    asyncio.run(_truncar_tabelas(engine))
    yield


@pytest.fixture
async def sessao_teste(
    fabrica_sessoes_teste: async_sessionmaker[AsyncSession],
    limpar_banco_teste: None,
) -> AsyncGenerator[AsyncSession]:
    """Fornece uma sessão assíncrona do banco de testes para o teste atual.

    Args:
        fabrica_sessoes_teste: Fábrica de sessões de teste.
        limpar_banco_teste: Garante a limpeza prévia das tabelas.

    Yields:
        AsyncSession: Sessão fechada automaticamente ao final do teste.
    """
    async with fabrica_sessoes_teste() as sessao:
        yield sessao


@dataclass(frozen=True, slots=True)
class UsuarioTeste:
    """Identidade leve de um usuário criado pela fixture de testes.

    Attributes:
        id: Identificador do usuário persistido.
        email: E-mail normalizado do usuário.
    """

    id: int
    email: str


@pytest.fixture
async def usuario_teste(sessao_teste: AsyncSession) -> UsuarioTeste:
    """Cria um usuário persistido no banco de testes.

    Args:
        sessao_teste: Sessão assíncrona exclusiva do teste.

    Returns:
        UsuarioTeste: Identificador e e-mail do usuário criado; valores
        imutáveis que não expiram em rollbacks da sessão ORM.
    """
    agora = datetime.now(UTC)
    modelo = UsuarioModel(
        email="usuario.teste@exemplo.com",
        senha_hash="hash-ficticio-de-teste",
        ativo=True,
        data_criacao=agora,
        data_atualizacao=agora,
    )
    async with sessao_teste.begin():
        criado = await UsuarioRepository(sessao_teste).criar(modelo)
    return UsuarioTeste(id=criado.id, email=criado.email)


@pytest.fixture
def aplicacao_teste(
    fabrica_sessoes_teste: async_sessionmaker[AsyncSession],
    limpar_banco_teste: None,
) -> Iterator[object]:
    """Sobrescreve a dependência de sessão para usar o banco de testes.

    Yields:
        FastAPI: Instância da aplicação com a dependência substituída.
    """

    async def obter_sessao_teste() -> AsyncGenerator[AsyncSession]:
        async with fabrica_sessoes_teste() as sessao:
            try:
                yield sessao
            except Exception:
                if sessao.in_transaction():
                    await sessao.rollback()
                raise

    app.dependency_overrides[obter_sessao] = obter_sessao_teste
    try:
        yield app
    finally:
        app.dependency_overrides.pop(obter_sessao, None)


@pytest.fixture
def client_anonimo(aplicacao_teste) -> Iterator[TestClient]:
    """Cliente HTTP sem cabeçalho de autenticação.

    Yields:
        TestClient: Cliente conectado à aplicação e ao banco de testes.
    """
    with TestClient(aplicacao_teste) as test_client:
        yield test_client


@pytest.fixture
def criar_cliente_autenticado(
    aplicacao_teste,
) -> Iterator[Callable[[str, str], TestClient]]:
    """Fábrica de clientes HTTP autenticados com usuários distintos.

    Yields:
        Callable[[str, str], TestClient]: Função que recebe e-mail e senha,
        cadastra o usuário, faz login e devolve um cliente com Bearer header.
    """
    clientes: list[TestClient] = []

    def _criar(email: str, senha: str) -> TestClient:
        cliente = TestClient(aplicacao_teste)
        cliente.__enter__()
        clientes.append(cliente)
        registro = cliente.post(
            "/auth/registrar",
            json={"email": email, "senha": senha},
        )
        assert registro.status_code == 201
        login = cliente.post(
            "/auth/entrar",
            json={"email": email, "senha": senha},
        )
        assert login.status_code == 200
        cliente.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
        return cliente

    try:
        yield _criar
    finally:
        for cliente in clientes:
            cliente.__exit__(None, None, None)


@pytest.fixture
def client(criar_cliente_autenticado) -> TestClient:
    """Cliente HTTP autenticado por padrão com um usuário de teste.

    Yields:
        TestClient: Cliente com Access Token Bearer do usuário padrão.
    """
    return criar_cliente_autenticado(
        _EMAIL_CLIENTE_PADRAO,
        _SENHA_CLIENTE_PADRAO,
    )
