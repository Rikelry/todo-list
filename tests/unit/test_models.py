"""Testes unitários da estrutura dos modelos ORM."""

import pytest
from app.database.models import RefreshTokenModel, TarefaModel, UsuarioModel
from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.dialects import postgresql

pytestmark = pytest.mark.unit


def test_tabela_tarefas_tem_colunas_esperadas():
    tabela = TarefaModel.__table__

    assert tabela.name == "tarefas"
    assert list(tabela.columns.keys()) == [
        "id",
        "usuario_id",
        "titulo",
        "descricao",
        "concluida",
        "tags",
        "data_criacao",
        "data_atualizacao",
    ]


def test_colunas_e_tipos_do_modelo_tarefa():
    colunas = TarefaModel.__table__.c

    assert isinstance(colunas.id.type, Integer)
    assert colunas.id.primary_key
    assert isinstance(colunas.usuario_id.type, Integer)
    assert isinstance(colunas.titulo.type, String)
    assert colunas.titulo.type.length == 100
    assert isinstance(colunas.descricao.type, String)
    assert colunas.descricao.type.length == 500
    assert isinstance(colunas.concluida.type, Boolean)
    assert isinstance(colunas.tags.type, postgresql.ARRAY)
    assert isinstance(colunas.tags.type.item_type, Text)
    assert isinstance(colunas.data_criacao.type, DateTime)
    assert colunas.data_criacao.type.timezone is True
    assert isinstance(colunas.data_atualizacao.type, DateTime)
    assert colunas.data_atualizacao.type.timezone is True


def test_colunas_obrigatorias_nao_sao_nulaveis():
    colunas = TarefaModel.__table__.c

    for nome in (
        "usuario_id",
        "titulo",
        "descricao",
        "concluida",
        "tags",
        "data_criacao",
        "data_atualizacao",
    ):
        assert colunas[nome].nullable is False


def test_tarefa_tem_fk_para_usuario_com_cascade_e_indice():
    tabela = TarefaModel.__table__

    fk = next(iter(tabela.foreign_key_constraints))
    assert [col.name for col in fk.columns] == ["usuario_id"]
    assert fk.referred_table.name == "usuarios"
    assert fk.ondelete == "CASCADE"
    assert any(
        indice.name == "ix_tarefas_usuario_id"
        and [col.name for col in indice.columns] == ["usuario_id"]
        for indice in tabela.indexes
    )


def test_tabela_usuarios_tem_colunas_e_unicidade_de_email():
    tabela = UsuarioModel.__table__

    assert tabela.name == "usuarios"
    assert list(tabela.columns.keys()) == [
        "id",
        "email",
        "senha_hash",
        "ativo",
        "data_criacao",
        "data_atualizacao",
    ]
    colunas = tabela.c
    assert colunas.id.primary_key
    assert isinstance(colunas.email.type, String)
    assert colunas.email.type.length == 255
    assert colunas.email.nullable is False
    assert isinstance(colunas.senha_hash.type, Text)
    assert colunas.senha_hash.nullable is False
    assert isinstance(colunas.ativo.type, Boolean)
    assert colunas.ativo.nullable is False
    assert colunas.ativo.server_default is not None
    for nome in ("data_criacao", "data_atualizacao"):
        assert isinstance(colunas[nome].type, DateTime)
        assert colunas[nome].type.timezone is True
        assert colunas[nome].nullable is False
    unicos = [
        constraint
        for constraint in tabela.constraints
        if constraint.__class__.__name__ == "UniqueConstraint"
    ]
    assert any(
        [col.name for col in constraint.columns] == ["email"] for constraint in unicos
    )


def test_tabela_refresh_tokens_tem_hash_unico_fk_e_indice():
    tabela = RefreshTokenModel.__table__

    assert tabela.name == "refresh_tokens"
    assert list(tabela.columns.keys()) == [
        "id",
        "usuario_id",
        "token_hash",
        "data_expiracao",
        "revogado_em",
        "data_criacao",
    ]
    colunas = tabela.c
    assert colunas.id.primary_key
    assert colunas.usuario_id.nullable is False
    assert isinstance(colunas.token_hash.type, String)
    assert colunas.token_hash.type.length == 64
    assert colunas.token_hash.nullable is False
    assert colunas.data_expiracao.type.timezone is True
    assert colunas.data_expiracao.nullable is False
    assert colunas.revogado_em.type.timezone is True
    assert colunas.revogado_em.nullable is True
    assert colunas.data_criacao.type.timezone is True
    assert colunas.data_criacao.nullable is False

    fk = next(iter(tabela.foreign_key_constraints))
    assert [col.name for col in fk.columns] == ["usuario_id"]
    assert fk.referred_table.name == "usuarios"
    assert fk.ondelete == "CASCADE"
    unicos = [
        constraint
        for constraint in tabela.constraints
        if constraint.__class__.__name__ == "UniqueConstraint"
    ]
    assert any(
        [col.name for col in constraint.columns] == ["token_hash"]
        for constraint in unicos
    )
    assert any(
        indice.name == "ix_refresh_tokens_usuario_id"
        and [col.name for col in indice.columns] == ["usuario_id"]
        for indice in tabela.indexes
    )
