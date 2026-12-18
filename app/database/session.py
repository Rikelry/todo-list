"""Gerenciamento da engine e das fábricas de sessão assíncronas."""

from functools import lru_cache

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings


@lru_cache
def get_engine() -> AsyncEngine:
    """Cria e reutiliza a engine assíncrona da aplicação.

    Returns:
        AsyncEngine: Engine configurada com ``DATABASE_URL`` e
        ``pool_pre_ping=True``.

    Notes:
        A engine é criada de forma preguiçosa, sem abrir conexão até a primeira
        operação. O cache pode ser limpo após :func:`dispose_engine`.
    """
    settings = get_settings()
    return create_async_engine(settings.database_url, pool_pre_ping=True)


@lru_cache
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Retorna a fábrica de sessões assíncronas vinculada à engine.

    Returns:
        async_sessionmaker[AsyncSession]: Fábrica com
        ``expire_on_commit=False`` e ``autoflush=False``.

    Notes:
        Cada chamada à fábrica cria uma sessão independente; a aplicação nunca
        compartilha uma mesma sessão entre requisições.
    """
    return async_sessionmaker(
        bind=get_engine(),
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


async def dispose_engine() -> None:
    """Fecha o pool de conexões e limpa os caches de engine e sessão.

    Deve ser chamada no encerramento da aplicação para liberar conexões com o
    PostgreSQL de forma ordenada.
    """
    if get_engine.cache_info().currsize:
        await get_engine().dispose()

    get_engine.cache_clear()
    get_session_factory.cache_clear()
