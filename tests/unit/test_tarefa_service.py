"""Testes unitários das regras de negócio das tarefas."""

import pytest
from app.core.exceptions import TarefaNaoEncontradaError
from app.schemas.tarefa import TarefaCreate, TarefaFiltros, TarefaPatch
from app.services import tarefa as tarefa_service

pytestmark = pytest.mark.unit


def test_criar_tarefa_gera_id_sequencial_e_campos_padrao():
    primeira = tarefa_service.criar_tarefa(TarefaCreate(titulo="Primeira"))
    segunda = tarefa_service.criar_tarefa(TarefaCreate(titulo="Segunda"))

    assert primeira.id == 1
    assert segunda.id == 2
    assert primeira.concluida is False
    assert primeira.descricao == ""
    assert primeira.tags == []
    assert primeira.data_criacao is not None
    assert primeira.data_atualizacao == primeira.data_criacao


def test_buscar_tarefa_inexistente_levanta_tarefa_nao_encontrada():
    with pytest.raises(TarefaNaoEncontradaError):
        tarefa_service.buscar_tarefa(999)


def test_excluir_tarefa_inexistente_levanta_tarefa_nao_encontrada():
    with pytest.raises(TarefaNaoEncontradaError):
        tarefa_service.excluir_tarefa(999)


def test_atualizar_parcialmente_preserva_campos_nao_enviados():
    criada = tarefa_service.criar_tarefa(
        TarefaCreate(titulo="Estudar", descricao="Conteúdo", tags=["python"])
    )

    atualizada = tarefa_service.atualizar_parcialmente_tarefa(
        criada.id, TarefaPatch(concluida=True)
    )

    assert atualizada.titulo == "Estudar"
    assert atualizada.descricao == "Conteúdo"
    assert atualizada.tags == ["python"]
    assert atualizada.concluida is True
    assert atualizada.data_criacao == criada.data_criacao
    assert atualizada.data_atualizacao >= criada.data_atualizacao


def test_atualizar_parcialmente_inexistente_levanta_tarefa_nao_encontrada():
    with pytest.raises(TarefaNaoEncontradaError):
        tarefa_service.atualizar_parcialmente_tarefa(1, TarefaPatch(concluida=True))


def test_listar_tarefas_calcula_total_paginas():
    assert tarefa_service.listar_tarefas(TarefaFiltros()).total_paginas == 0

    for numero in range(3):
        tarefa_service.criar_tarefa(TarefaCreate(titulo=f"Tarefa {numero}"))

    primeira_pagina = tarefa_service.listar_tarefas(TarefaFiltros(limite=2))
    ultima_pagina = tarefa_service.listar_tarefas(TarefaFiltros(limite=2, pagina=2))

    assert primeira_pagina.total == 3
    assert primeira_pagina.total_paginas == 2
    assert len(primeira_pagina.tarefas) == 2

    assert ultima_pagina.total_paginas == 2
    assert len(ultima_pagina.tarefas) == 1
