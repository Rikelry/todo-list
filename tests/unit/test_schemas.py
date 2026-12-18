"""Testes unitários dos schemas Pydantic de entrada."""

import pytest
from app.schemas.base import PatchSchema
from app.schemas.tarefa import TarefaCreate, TarefaFiltros, TarefaPatch, TarefaUpdate
from pydantic import ValidationError

pytestmark = pytest.mark.unit


def test_tarefa_filtros_rejeita_periodo_invertido():
    with pytest.raises(ValidationError) as exc_info:
        TarefaFiltros(data_inicio="2026-12-10", data_fim="2026-12-01")

    assert "data_inicio não pode ser posterior a data_fim" in str(exc_info.value)


def test_tarefa_filtros_aceita_periodo_com_datas_iguais():
    filtros = TarefaFiltros(data_inicio="2026-12-01", data_fim="2026-12-01")

    assert filtros.data_inicio == filtros.data_fim


def test_tarefa_patch_rejeita_corpo_vazio():
    with pytest.raises(ValidationError) as exc_info:
        TarefaPatch()

    assert "Informe ao menos um campo para atualização" in str(exc_info.value)


def test_tarefa_patch_rejeita_nulo_em_campo_nao_anulavel():
    with pytest.raises(ValidationError) as exc_info:
        TarefaPatch(titulo=None)

    assert "Campos que não aceitam valor nulo: titulo" in str(exc_info.value)


def test_tarefa_patch_aceita_campos_parciais():
    patch = TarefaPatch(concluida=True, tags=["python"])

    assert patch.model_dump(exclude_unset=True) == {
        "concluida": True,
        "tags": ["python"],
    }


def test_tarefa_patch_rejeita_campo_desconhecido():
    with pytest.raises(ValidationError):
        TarefaPatch(prioridade="alta")


def test_tarefa_create_rejeita_campo_desconhecido():
    with pytest.raises(ValidationError):
        TarefaCreate(titulo="Estudar Python", extra="indevido")


def test_tarefa_update_rejeita_campo_desconhecido():
    with pytest.raises(ValidationError):
        TarefaUpdate(titulo="Estudar Python", concluida=False, prioridade="alta")


def test_patch_schema_permite_nulo_em_campo_declarado_anulavel():
    class ExemploPatch(PatchSchema):
        titulo: str | None = None
        categoria_id: int | None = None
        campos_nullaveis = frozenset({"categoria_id"})

    patch = ExemploPatch(categoria_id=None)

    assert patch.model_dump(exclude_unset=True) == {"categoria_id": None}

    with pytest.raises(ValidationError):
        ExemploPatch(titulo=None)


def test_tarefa_create_normaliza_espacos():
    tarefa = TarefaCreate(
        titulo="  Estudar  ",
        descricao="  ",
        tags=["  python  "],
    )

    assert tarefa.titulo == "Estudar"
    assert tarefa.descricao == ""
    assert tarefa.tags == ["python"]


def test_tarefa_create_rejeita_titulo_so_com_espacos():
    with pytest.raises(ValidationError):
        TarefaCreate(titulo="   ")


def test_tarefa_patch_rejeita_titulo_so_com_espacos():
    with pytest.raises(ValidationError):
        TarefaPatch(titulo="   ")


@pytest.mark.parametrize(
    "dados",
    [
        {"titulo": "a\x00b"},
        {"titulo": "Tarefa", "descricao": "a\x00b"},
        {"titulo": "Tarefa", "tags": ["a\x00b"]},
    ],
)
def test_tarefa_create_rejeita_caractere_nulo(dados):
    with pytest.raises(ValidationError):
        TarefaCreate(**dados)


@pytest.mark.parametrize(
    "tags",
    [
        [""],
        ["a" * 51],
        ["tag"] * 21,
    ],
)
def test_tarefa_create_rejeita_tags_invalidas(tags):
    with pytest.raises(ValidationError):
        TarefaCreate(titulo="Tarefa", tags=tags)


def test_tarefa_filtros_rejeita_pagina_acima_do_maximo():
    with pytest.raises(ValidationError):
        TarefaFiltros(pagina=10_001)


@pytest.mark.parametrize(
    "dados",
    [
        {"tag": ""},
        {"titulo": ""},
        {"tag": "a" * 51},
        {"titulo": "a" * 101},
    ],
)
def test_tarefa_filtros_rejeita_texto_vazio_ou_longo(dados):
    with pytest.raises(ValidationError):
        TarefaFiltros(**dados)


def test_tarefa_filtros_normaliza_espacos():
    filtros = TarefaFiltros(tag="  python  ", titulo="  estudar  ")

    assert filtros.tag == "python"
    assert filtros.titulo == "estudar"
