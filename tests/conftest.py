"""Fixtures compartilhadas dos testes unitários e de integração."""

import asyncio
import os
from collections.abc import AsyncGenerator, Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from app.api.deps import obter_sessao
from app.main import app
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


async def _truncar_tabela_tarefas(engine: AsyncEngine) -> None:
    """Limpa a tabela de tarefas e reinicia a sequência de identificadores.

    Args:
        engine: Engine assíncrona conectada ao banco de testes.
    """
    async with engine.begin() as conexao:
        await conexao.execute(text("TRUNCATE TABLE tarefas RESTART IDENTITY CASCADE"))


@pytest.fixture(scope="session")
def preparar_banco_teste() -> Iterator[str]:
    """Aplica as migrações no banco de testes antes da sessão de testes.

    Yields:
        str: URL validada do banco de testes.
    """
    url = _obter_url_banco_teste()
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
    """Trunca a tabela de tarefas antes de cada teste de integração.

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
    asyncio.run(_truncar_tabela_tarefas(engine))
    yield


@pytest.fixture
async def sessao_teste(
    fabrica_sessoes_teste: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncSession]:
    """Fornece uma sessão assíncrona do banco de testes para o teste atual.

    Args:
        fabrica_sessoes_teste: Fábrica de sessões de teste.

    Yields:
        AsyncSession: Sessão fechada automaticamente ao final do teste.
    """
    async with fabrica_sessoes_teste() as sessao:
        yield sessao


@pytest.fixture
def client(
    fabrica_sessoes_teste: async_sessionmaker[AsyncSession],
) -> Iterator[TestClient]:
    """Cria um ``TestClient`` usando sessões reais do banco de testes.

    Substitui a dependência :func:`~app.api.deps.obter_sessao` por uma versão
    que abre e fecha uma sessão própria por requisição, com ``rollback`` em
    caso de exceção.

    Args:
        fabrica_sessoes_teste: Fábrica de sessões do banco de testes.

    Yields:
        TestClient: Cliente HTTP de integração conectado ao banco real de
        testes.
    """

    async def obter_sessao_teste() -> AsyncGenerator[AsyncSession]:
        async with fabrica_sessoes_teste() as sessao:
            try:
                yield sessao
            except Exception:
                await sessao.rollback()
                raise

    app.dependency_overrides[obter_sessao] = obter_sessao_teste
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(obter_sessao, None)
