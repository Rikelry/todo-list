"""Testes unitários da estrutura do modelo ORM de tarefas."""

import pytest
from app.database.models import TarefaModel
from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.dialects import postgresql

pytestmark = pytest.mark.unit


def test_tabela_tarefas_tem_colunas_esperadas():
    tabela = TarefaModel.__table__

    assert tabela.name == "tarefas"
    assert list(tabela.columns.keys()) == [
        "id",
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
        "titulo",
        "descricao",
        "concluida",
        "tags",
        "data_criacao",
        "data_atualizacao",
    ):
        assert colunas[nome].nullable is False
