"""Testes de integração das migrações Alembic contra PostgreSQL real."""

import asyncio
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

RAIZ_PROJETO = Path(__file__).resolve().parents[2]


def _config_alembic(url: str) -> Config:
    """Monta a configuração do projeto apontando para a URL de testes."""
    config = Config(str(RAIZ_PROJETO / "alembic.ini"))
    config.set_main_option("script_location", str(RAIZ_PROJETO / "alembic"))
    config.set_main_option("sqlalchemy.url", url)
    return config


async def _inspecionar_banco(url: str) -> dict[str, object]:
    """Consulta metadados da tabela e revisão Alembic no banco de testes."""
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as conexao:
            existe = await conexao.run_sync(
                lambda sync_conexao: inspect(sync_conexao).has_table("tarefas")
            )
            if not existe:
                return {"existe": False}

            colunas = await conexao.run_sync(
                lambda sync_conexao: inspect(sync_conexao).get_columns("tarefas")
            )
            chave_primaria = await conexao.run_sync(
                lambda sync_conexao: inspect(sync_conexao).get_pk_constraint("tarefas")
            )
            revisao = await conexao.scalar(
                text("SELECT version_num FROM alembic_version")
            )
            return {
                "existe": True,
                "colunas": {coluna["name"]: coluna for coluna in colunas},
                "chave_primaria": chave_primaria["constrained_columns"],
                "revisao": revisao,
            }
    finally:
        await engine.dispose()


async def _inserir_somente_titulo(url: str) -> dict[str, object]:
    """Insere uma linha mínima usando apenas os defaults do banco."""
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as conexao:
            resultado = await conexao.execute(
                text(
                    "INSERT INTO tarefas (titulo) VALUES ('Via migração') "
                    "RETURNING id, descricao, concluida, tags, "
                    "data_criacao, data_atualizacao"
                )
            )
            linha = resultado.one()
            return {
                "id": linha.id,
                "descricao": linha.descricao,
                "concluida": linha.concluida,
                "tags": linha.tags,
                "data_criacao": linha.data_criacao,
                "data_atualizacao": linha.data_atualizacao,
            }
    finally:
        await engine.dispose()


def test_migracao_cria_tabela_com_defaults_e_reverte_para_base(
    preparar_banco_teste,
):
    url = preparar_banco_teste
    config = _config_alembic(url)

    try:
        command.downgrade(config, "base")
        banco_revertido = asyncio.run(_inspecionar_banco(url))
        assert banco_revertido == {"existe": False}

        command.upgrade(config, "head")
        banco_migrado = asyncio.run(_inspecionar_banco(url))

        assert banco_migrado["existe"] is True
        assert banco_migrado["revisao"] == "0001_criar_tarefas"

        colunas = banco_migrado["colunas"]
        assert list(colunas.keys()) == [
            "id",
            "titulo",
            "descricao",
            "concluida",
            "tags",
            "data_criacao",
            "data_atualizacao",
        ]
        assert banco_migrado["chave_primaria"] == ["id"]
        assert colunas["titulo"]["nullable"] is False
        assert colunas["data_criacao"]["type"].timezone is True
        assert colunas["data_atualizacao"]["type"].timezone is True

        linha = asyncio.run(_inserir_somente_titulo(url))
        assert linha["id"] == 1
        assert linha["descricao"] == ""
        assert linha["concluida"] is False
        assert linha["tags"] == []
        assert linha["data_criacao"] is not None
        assert linha["data_atualizacao"] is not None
    finally:
        command.upgrade(config, "head")
