"""Ambiente de execução das migrações Alembic em modo assíncrono."""

import asyncio
from logging.config import fileConfig

from alembic import context
from app.core.config import get_settings
from app.database.base import Base
from app.database.models import (  # noqa: F401
    RefreshTokenModel,
    TarefaModel,
    UsuarioModel,
)
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _obter_database_url() -> str:
    """Resolve a URL do banco usada pela migração.

    Retorna a URL configurada explicitamente em ``sqlalchemy.url`` (usada em
    testes e comandos programáticos) ou, quando vazia, ``DATABASE_URL`` de
    :class:`~app.core.config.Settings`.

    Returns:
        str: URL assíncrona do PostgreSQL.
    """
    url_configurada = config.get_main_option("sqlalchemy.url")
    if url_configurada:
        return url_configurada
    return get_settings().database_url


def run_migrations_offline() -> None:
    """Executa as migrações no modo offline, gerando SQL sem conexão."""
    context.configure(
        url=_obter_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Executa as migrações usando uma conexão síncrona emulada pelo Alembic.

    Args:
        connection: Conexão fornecida por ``connection.run_sync``.
    """
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Executa as migrações online com engine assíncrona."""
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = _obter_database_url()

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Ponto de entrada síncrono para as migrações online."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
