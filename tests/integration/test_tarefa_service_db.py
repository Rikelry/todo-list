"""Testes de integração dos services de tarefas com PostgreSQL real."""

from datetime import timedelta

import pytest
from app.core.exceptions import TarefaNaoEncontradaError
from app.database.models import TarefaModel
from app.repositories.tarefa import TarefaRepository
from app.schemas.tarefa import (
    TarefaCreate,
    TarefaFiltros,
    TarefaPatch,
    TarefaUpdate,
)
from app.services import tarefa as tarefa_service
from sqlalchemy import func, select

pytestmark = pytest.mark.integration


async def _contar_tarefas(fabrica_sessoes) -> int:
    """Conta tarefas persistidas usando uma sessão independente."""
    async with fabrica_sessoes() as sessao:
        resultado = await sessao.execute(select(func.count()).select_from(TarefaModel))
        return resultado.scalar_one()


async def test_criar_tarefa_persiste_entre_sessoes(
    sessao_teste,
    fabrica_sessoes_teste,
):
    criada = await tarefa_service.criar_tarefa(
        sessao_teste,
        TarefaCreate(
            titulo="Estudar PostgreSQL",
            descricao="Persistência real",
            tags=["python", "banco"],
        ),
    )

    async with fabrica_sessoes_teste() as outra_sessao:
        encontrada = await tarefa_service.buscar_tarefa(outra_sessao, criada.id)

    assert criada.id == 1
    assert encontrada.id == 1
    assert encontrada.titulo == "Estudar PostgreSQL"
    assert encontrada.descricao == "Persistência real"
    assert encontrada.concluida is False
    assert encontrada.tags == ["python", "banco"]
    assert encontrada.data_criacao.utcoffset() == timedelta(0)
    assert encontrada.data_atualizacao == encontrada.data_criacao


async def test_atualizar_tarefa_persiste_e_preserva_data_criacao(
    sessao_teste,
    fabrica_sessoes_teste,
):
    criada = await tarefa_service.criar_tarefa(
        sessao_teste, TarefaCreate(titulo="Original", tags=["python"])
    )

    atualizada = await tarefa_service.atualizar_tarefa(
        sessao_teste,
        criada.id,
        TarefaUpdate(
            titulo="Atualizada",
            descricao="Nova descrição",
            concluida=True,
            tags=["fastapi"],
        ),
    )

    async with fabrica_sessoes_teste() as outra_sessao:
        persistida = await tarefa_service.buscar_tarefa(outra_sessao, criada.id)

    assert atualizada.titulo == "Atualizada"
    assert persistida.titulo == "Atualizada"
    assert persistida.descricao == "Nova descrição"
    assert persistida.concluida is True
    assert persistida.tags == ["fastapi"]
    assert persistida.data_criacao == criada.data_criacao
    assert persistida.data_atualizacao >= criada.data_atualizacao


async def test_atualizar_parcialmente_persiste_apenas_campos_enviados(
    sessao_teste,
    fabrica_sessoes_teste,
):
    criada = await tarefa_service.criar_tarefa(
        sessao_teste,
        TarefaCreate(
            titulo="Estudar",
            descricao="Conteúdo",
            tags=["python"],
        ),
    )

    atualizada = await tarefa_service.atualizar_parcialmente_tarefa(
        sessao_teste,
        criada.id,
        TarefaPatch(tags=["fastapi"]),
    )

    async with fabrica_sessoes_teste() as outra_sessao:
        persistida = await tarefa_service.buscar_tarefa(outra_sessao, criada.id)

    assert atualizada.tags == ["fastapi"]
    assert persistida.titulo == "Estudar"
    assert persistida.descricao == "Conteúdo"
    assert persistida.tags == ["fastapi"]
    assert persistida.data_criacao == criada.data_criacao
    assert persistida.data_atualizacao >= criada.data_atualizacao


async def test_excluir_tarefa_remove_do_banco(
    sessao_teste,
    fabrica_sessoes_teste,
):
    criada = await tarefa_service.criar_tarefa(
        sessao_teste, TarefaCreate(titulo="Excluir")
    )

    await tarefa_service.excluir_tarefa(sessao_teste, criada.id)

    async with fabrica_sessoes_teste() as outra_sessao:
        with pytest.raises(TarefaNaoEncontradaError):
            await tarefa_service.buscar_tarefa(outra_sessao, criada.id)


async def test_operacoes_em_tarefa_inexistente_levantam_erro_de_dominio(
    sessao_teste,
):
    with pytest.raises(TarefaNaoEncontradaError):
        await tarefa_service.buscar_tarefa(sessao_teste, 999)

    with pytest.raises(TarefaNaoEncontradaError):
        await tarefa_service.atualizar_tarefa(
            sessao_teste,
            999,
            TarefaUpdate(
                titulo="Inexistente",
                descricao="",
                concluida=False,
                tags=[],
            ),
        )

    with pytest.raises(TarefaNaoEncontradaError):
        await tarefa_service.atualizar_parcialmente_tarefa(
            sessao_teste, 999, TarefaPatch(concluida=True)
        )

    with pytest.raises(TarefaNaoEncontradaError):
        await tarefa_service.excluir_tarefa(sessao_teste, 999)


async def test_listar_tarefas_com_paginacao_real(
    sessao_teste,
    fabrica_sessoes_teste,
):
    for numero in range(3):
        await tarefa_service.criar_tarefa(
            sessao_teste, TarefaCreate(titulo=f"Tarefa {numero}")
        )

    resultado = await tarefa_service.listar_tarefas(
        sessao_teste, TarefaFiltros(limite=2, pagina=2)
    )

    assert await _contar_tarefas(fabrica_sessoes_teste) == 3
    assert resultado.pagina == 2
    assert resultado.limite == 2
    assert resultado.total == 3
    assert resultado.total_paginas == 2
    assert [tarefa.titulo for tarefa in resultado.tarefas] == ["Tarefa 2"]


async def test_criar_tarefa_faz_rollback_quando_repositorio_falha(
    sessao_teste,
    fabrica_sessoes_teste,
    monkeypatch,
):
    async def criar_com_falha(self, tarefa):
        raise RuntimeError("falha simulada na persistência")

    monkeypatch.setattr(TarefaRepository, "criar", criar_com_falha)

    with pytest.raises(RuntimeError, match="falha simulada"):
        await tarefa_service.criar_tarefa(
            sessao_teste, TarefaCreate(titulo="Não deve persistir")
        )

    assert await _contar_tarefas(fabrica_sessoes_teste) == 0


async def test_atualizar_tarefa_faz_rollback_quando_repositorio_falha(
    sessao_teste,
    fabrica_sessoes_teste,
    monkeypatch,
):
    criada = await tarefa_service.criar_tarefa(
        sessao_teste, TarefaCreate(titulo="Original")
    )

    async def salvar_com_falha(self, tarefa):
        raise RuntimeError("falha simulada ao salvar")

    monkeypatch.setattr(TarefaRepository, "salvar", salvar_com_falha)

    with pytest.raises(RuntimeError, match="falha simulada"):
        await tarefa_service.atualizar_parcialmente_tarefa(
            sessao_teste,
            criada.id,
            TarefaPatch(titulo="Alterado"),
        )

    async with fabrica_sessoes_teste() as outra_sessao:
        persistida = await tarefa_service.buscar_tarefa(outra_sessao, criada.id)

    assert persistida.titulo == "Original"
