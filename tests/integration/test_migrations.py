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

_TABELAS_APLICACAO = ("usuarios", "refresh_tokens", "tarefas")


def _config_alembic(url: str) -> Config:
    """Monta a configuração do projeto apontando para a URL de testes."""
    config = Config(str(RAIZ_PROJETO / "alembic.ini"))
    config.set_main_option("script_location", str(RAIZ_PROJETO / "alembic"))
    config.set_main_option("sqlalchemy.url", url)
    return config


async def _inspecionar_banco(url: str) -> dict[str, object]:
    """Consulta tabelas, colunas, constraints, índices e revisão Alembic."""
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as conexao:
            tabelas = await conexao.run_sync(
                lambda sync: inspect(sync).get_table_names()
            )
            revisao = None
            if "alembic_version" in tabelas:
                revisao = await conexao.scalar(
                    text("SELECT version_num FROM alembic_version")
                )

            dados: dict[str, object] = {
                "tabelas": set(tabelas),
                "revisao": revisao,
            }
            for nome in _TABELAS_APLICACAO:
                if nome not in tabelas:
                    continue
                dados[nome] = await conexao.run_sync(
                    lambda sync, tabela=nome: {
                        "colunas": {
                            coluna["name"]: coluna
                            for coluna in inspect(sync).get_columns(tabela)
                        },
                        "ordem_colunas": [
                            coluna["name"]
                            for coluna in inspect(sync).get_columns(tabela)
                        ],
                        "chave_primaria": inspect(sync).get_pk_constraint(tabela)[
                            "constrained_columns"
                        ],
                        "fks": inspect(sync).get_foreign_keys(tabela),
                        "unicos": inspect(sync).get_unique_constraints(tabela),
                        "indices": inspect(sync).get_indexes(tabela),
                    }
                )
            return dados
    finally:
        await engine.dispose()


async def _inserir_e_verificar_defaults(url: str) -> dict[str, object]:
    """Insere usuário e tarefa mínimos após ``head`` para validar defaults."""
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as conexao:
            usuario = (
                await conexao.execute(
                    text(
                        "INSERT INTO usuarios (email, senha_hash) "
                        "VALUES ('migracao@exemplo.com', 'hash') "
                        "RETURNING id, ativo, data_criacao, data_atualizacao"
                    )
                )
            ).one()
            tarefa = (
                await conexao.execute(
                    text(
                        "INSERT INTO tarefas (usuario_id, titulo) "
                        "VALUES (:usuario_id, 'Via migração') "
                        "RETURNING id, descricao, concluida, tags, "
                        "data_criacao, data_atualizacao"
                    ),
                    {"usuario_id": usuario.id},
                )
            ).one()
            await conexao.execute(
                text("DELETE FROM usuarios WHERE id = :id"),
                {"id": usuario.id},
            )
            tarefas_restantes = await conexao.scalar(
                text("SELECT count(*) FROM tarefas")
            )
            return {
                "usuario_id": usuario.id,
                "ativo": usuario.ativo,
                "usuario_data_criacao": usuario.data_criacao,
                "usuario_data_atualizacao": usuario.data_atualizacao,
                "tarefa_id": tarefa.id,
                "descricao": tarefa.descricao,
                "concluida": tarefa.concluida,
                "tags": tarefa.tags,
                "data_criacao": tarefa.data_criacao,
                "data_atualizacao": tarefa.data_atualizacao,
                "tarefas_restantes_apos_cascade": tarefas_restantes,
            }
    finally:
        await engine.dispose()


async def _executar_sql(url: str, comando: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as conexao:
            await conexao.execute(text(comando))
    finally:
        await engine.dispose()


async def _contar_tarefas(url: str) -> int:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as conexao:
            return int(await conexao.scalar(text("SELECT count(*) FROM tarefas")))
    finally:
        await engine.dispose()


def test_migracoes_criam_schema_completo_e_revertem_para_base(
    preparar_banco_teste,
):
    url = preparar_banco_teste
    config = _config_alembic(url)

    try:
        command.downgrade(config, "base")
        banco_revertido = asyncio.run(_inspecionar_banco(url))
        for tabela in _TABELAS_APLICACAO:
            assert tabela not in banco_revertido["tabelas"]

        command.upgrade(config, "head")
        banco = asyncio.run(_inspecionar_banco(url))

        assert banco["revisao"] == "0003_usuario_id_tarefas"
        assert set(_TABELAS_APLICACAO).issubset(banco["tabelas"])

        usuarios = banco["usuarios"]
        assert usuarios["ordem_colunas"] == [
            "id",
            "email",
            "senha_hash",
            "ativo",
            "data_criacao",
            "data_atualizacao",
        ]
        assert usuarios["chave_primaria"] == ["id"]
        colunas_usuarios = usuarios["colunas"]
        assert colunas_usuarios["email"]["nullable"] is False
        assert colunas_usuarios["email"]["type"].length == 255
        assert colunas_usuarios["senha_hash"]["type"].__class__.__name__ == "TEXT"
        assert colunas_usuarios["ativo"]["nullable"] is False
        assert colunas_usuarios["data_criacao"]["type"].timezone is True
        assert colunas_usuarios["data_atualizacao"]["type"].timezone is True
        assert any(
            constraint["column_names"] == ["email"] for constraint in usuarios["unicos"]
        )

        refresh_tokens = banco["refresh_tokens"]
        assert refresh_tokens["ordem_colunas"] == [
            "id",
            "usuario_id",
            "token_hash",
            "data_expiracao",
            "revogado_em",
            "data_criacao",
        ]
        assert refresh_tokens["chave_primaria"] == ["id"]
        colunas_tokens = refresh_tokens["colunas"]
        assert colunas_tokens["usuario_id"]["nullable"] is False
        assert colunas_tokens["token_hash"]["nullable"] is False
        assert colunas_tokens["token_hash"]["type"].length == 64
        assert colunas_tokens["data_expiracao"]["type"].timezone is True
        assert colunas_tokens["revogado_em"]["nullable"] is True
        assert colunas_tokens["revogado_em"]["type"].timezone is True
        assert colunas_tokens["data_criacao"]["type"].timezone is True
        fk_tokens = refresh_tokens["fks"][0]
        assert fk_tokens["constrained_columns"] == ["usuario_id"]
        assert fk_tokens["referred_table"] == "usuarios"
        assert fk_tokens["referred_columns"] == ["id"]
        assert fk_tokens["options"].get("ondelete") == "CASCADE"
        assert any(
            constraint["column_names"] == ["token_hash"]
            for constraint in refresh_tokens["unicos"]
        )
        assert any(
            indice["name"] == "ix_refresh_tokens_usuario_id"
            and indice["column_names"] == ["usuario_id"]
            for indice in refresh_tokens["indices"]
        )

        tarefas = banco["tarefas"]
        assert tarefas["ordem_colunas"] == [
            "id",
            "titulo",
            "descricao",
            "concluida",
            "tags",
            "data_criacao",
            "data_atualizacao",
            "usuario_id",
        ]
        assert tarefas["chave_primaria"] == ["id"]
        assert tarefas["colunas"]["usuario_id"]["nullable"] is False
        fk_tarefas = tarefas["fks"][0]
        assert fk_tarefas["constrained_columns"] == ["usuario_id"]
        assert fk_tarefas["referred_table"] == "usuarios"
        assert fk_tarefas["options"].get("ondelete") == "CASCADE"
        assert any(
            indice["name"] == "ix_tarefas_usuario_id"
            and indice["column_names"] == ["usuario_id"]
            for indice in tarefas["indices"]
        )

        command.check(config)

        dados = asyncio.run(_inserir_e_verificar_defaults(url))
        assert dados["usuario_id"] == 1
        assert dados["ativo"] is True
        assert dados["usuario_data_criacao"] is not None
        assert dados["usuario_data_atualizacao"] is not None
        assert dados["tarefa_id"] == 1
        assert dados["descricao"] == ""
        assert dados["concluida"] is False
        assert dados["tags"] == []
        assert dados["data_criacao"] is not None
        assert dados["data_atualizacao"] is not None
        assert dados["tarefas_restantes_apos_cascade"] == 0
    finally:
        command.upgrade(config, "head")


def test_migracao_0003_falha_com_seguranca_quando_ha_tarefas_sem_dono(
    preparar_banco_teste,
):
    url = preparar_banco_teste
    config = _config_alembic(url)

    try:
        command.downgrade(config, "base")
        command.upgrade(config, "0002_usuarios_refresh_tokens")
        asyncio.run(
            _executar_sql(
                url,
                "INSERT INTO tarefas (titulo) VALUES ('Sem proprietário')",
            )
        )

        with pytest.raises(RuntimeError, match="tabela tarefas"):
            command.upgrade(config, "head")

        banco = asyncio.run(_inspecionar_banco(url))
        assert banco["revisao"] == "0002_usuarios_refresh_tokens"
        assert "usuario_id" not in banco["tarefas"]["colunas"]
        assert asyncio.run(_contar_tarefas(url)) == 1

        asyncio.run(_executar_sql(url, "DELETE FROM tarefas"))
        command.upgrade(config, "head")
        banco_final = asyncio.run(_inspecionar_banco(url))
        assert banco_final["revisao"] == "0003_usuario_id_tarefas"
        assert "usuario_id" in banco_final["tarefas"]["colunas"]
    finally:
        command.upgrade(config, "head")
