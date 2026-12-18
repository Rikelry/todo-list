"""Regras de negócio das tarefas.

Nesta etapa o armazenamento é mantido em memória, no escopo do módulo. A
partir da Etapa 3 os dados passarão a ser persistidos em PostgreSQL com
SQLAlchemy assíncrono, preservando as regras implementadas aqui.
"""

import math
from datetime import datetime

from app.core.exceptions import TarefaNaoEncontradaError
from app.schemas.tarefa import (
    Tarefa,
    TarefaCreate,
    TarefaFiltros,
    TarefaListResponse,
    TarefaPatch,
    TarefaUpdate,
)

# ARMAZENAMENTO EM MEMÓRIA (substituído por PostgreSQL na Etapa 3)
tarefas: list[Tarefa] = []
proximo_id = 1


def listar_tarefas(filtros: TarefaFiltros) -> TarefaListResponse:
    """Lista tarefas aplicando filtros, ordenação e paginação.

    Os filtros são combinados entre si: primeiro aplica-se cada critério
    informado, depois ordena-se o resultado e, por fim, recorta-se a página
    solicitada.

    Args:
        filtros: Filtros, ordenação e paginação já validados.

    Returns:
        TarefaListResponse: Metadados de paginação e tarefas da página.

    Notes:
        A paginação é calculada sobre a lista já filtrada e ordenada, com
        deslocamento ``(pagina - 1) * limite``.
    """
    resultado = tarefas.copy()

    # FILTRO POR SITUAÇÃO
    if filtros.concluida is not None:
        resultado = [
            tarefa for tarefa in resultado if tarefa.concluida == filtros.concluida
        ]

    # FILTRO POR TAG
    if filtros.tag is not None:
        resultado = [
            tarefa
            for tarefa in resultado
            if any(filtros.tag.casefold() == item.casefold() for item in tarefa.tags)
        ]

    # FILTRO POR TÍTULO
    if filtros.titulo is not None:
        resultado = [
            tarefa
            for tarefa in resultado
            if filtros.titulo.casefold() in tarefa.titulo.casefold()
        ]

    # FILTRO POR PERÍODO
    if filtros.data_inicio is not None:
        resultado = [
            tarefa
            for tarefa in resultado
            if tarefa.data_criacao.date() >= filtros.data_inicio
        ]

    if filtros.data_fim is not None:
        resultado = [
            tarefa
            for tarefa in resultado
            if tarefa.data_criacao.date() <= filtros.data_fim
        ]

    # ORDENAÇÃO
    resultado.sort(
        key=lambda tarefa: getattr(tarefa, filtros.ordenar_por),
        reverse=(filtros.ordem == "desc"),
    )

    # PAGINAÇÃO
    total = len(resultado)

    inicio = (filtros.pagina - 1) * filtros.limite
    fim = inicio + filtros.limite

    tarefas_paginadas = resultado[inicio:fim]

    return TarefaListResponse(
        pagina=filtros.pagina,
        limite=filtros.limite,
        total=total,
        total_paginas=_calcular_total_paginas(total, filtros.limite),
        tarefas=tarefas_paginadas,
    )


def buscar_tarefa(tarefa_id: int) -> Tarefa:
    """Busca uma tarefa pelo identificador.

    Args:
        tarefa_id: Identificador único da tarefa.

    Returns:
        Tarefa: Objeto correspondente à tarefa encontrada.

    Raises:
        TarefaNaoEncontradaError: Quando a tarefa não existe.
    """
    for tarefa in tarefas:
        if tarefa.id == tarefa_id:
            return tarefa

    raise TarefaNaoEncontradaError()


def criar_tarefa(dados: TarefaCreate) -> Tarefa:
    """Cadastra uma nova tarefa pendente.

    Gera um identificador sequencial e registra as datas de criação e de
    atualização com o instante da operação.

    Args:
        dados: Dados validados de criação da tarefa.

    Returns:
        Tarefa: Tarefa recém-cadastrada.

    Notes:
        O identificador é controlado pela variável ``proximo_id``, que é
        reiniciada entre os testes pela fixture de limpeza do armazenamento.
    """
    global proximo_id

    agora = datetime.now()

    nova_tarefa = Tarefa(
        id=proximo_id,
        titulo=dados.titulo,
        descricao=dados.descricao,
        concluida=False,
        tags=dados.tags,
        data_criacao=agora,
        data_atualizacao=agora,
    )

    tarefas.append(nova_tarefa)
    proximo_id += 1

    return nova_tarefa


def atualizar_tarefa(tarefa_id: int, dados: TarefaUpdate) -> Tarefa:
    """Atualiza integralmente uma tarefa existente (PUT).

    Substitui os dados editáveis pela versão enviada, preserva a data de
    criação e renova a data de atualização.

    Args:
        tarefa_id: Identificador único da tarefa.
        dados: Dados completos da tarefa.

    Returns:
        Tarefa: Tarefa atualizada.

    Raises:
        TarefaNaoEncontradaError: Quando a tarefa não existe.
    """
    tarefa = buscar_tarefa(tarefa_id)

    tarefa_atualizada = Tarefa(
        id=tarefa.id,
        titulo=dados.titulo,
        descricao=dados.descricao,
        concluida=dados.concluida,
        tags=dados.tags,
        data_criacao=tarefa.data_criacao,
        data_atualizacao=datetime.now(),
    )

    _substituir_tarefa(tarefa_atualizada)
    return tarefa_atualizada


def atualizar_parcialmente_tarefa(tarefa_id: int, dados: TarefaPatch) -> Tarefa:
    """Atualiza apenas os campos informados de uma tarefa existente (PATCH).

    Campos omitidos no corpo da requisição permanecem inalterados. A data de
    criação é preservada e a data de atualização é renovada.

    Args:
        tarefa_id: Identificador único da tarefa.
        dados: Campos a alterar, já validados.

    Returns:
        Tarefa: Tarefa atualizada.

    Raises:
        TarefaNaoEncontradaError: Quando a tarefa não existe.

    Notes:
        ``model_dump(exclude_unset=True)`` garante que apenas os campos
        efetivamente enviados sejam aplicados. As regras de nulabilidade e de
        corpo vazio ficam a cargo de :class:`~app.schemas.tarefa.TarefaPatch`.
    """
    tarefa = buscar_tarefa(tarefa_id)

    alteracoes = dados.model_dump(exclude_unset=True)
    tarefa_atualizada = tarefa.model_copy(
        update={**alteracoes, "data_atualizacao": datetime.now()}
    )

    _substituir_tarefa(tarefa_atualizada)
    return tarefa_atualizada


def excluir_tarefa(tarefa_id: int) -> None:
    """Exclui fisicamente uma tarefa existente.

    Args:
        tarefa_id: Identificador único da tarefa.

    Raises:
        TarefaNaoEncontradaError: Quando a tarefa não existe.
    """
    for indice, tarefa in enumerate(tarefas):
        if tarefa.id == tarefa_id:
            tarefas.pop(indice)
            return

    raise TarefaNaoEncontradaError()


def _calcular_total_paginas(total: int, limite: int) -> int:
    """Calcula o número de páginas de uma listagem.

    Args:
        total: Quantidade total de itens após os filtros.
        limite: Quantidade máxima de itens por página.

    Returns:
        int: Total de páginas; ``0`` quando não há itens.
    """
    if total == 0:
        return 0
    return math.ceil(total / limite)


def _substituir_tarefa(tarefa_atualizada: Tarefa) -> None:
    """Substitui a tarefa de mesmo identificador na lista em memória.

    Args:
        tarefa_atualizada: Nova versão da tarefa.

    Raises:
        TarefaNaoEncontradaError: Quando não há tarefa com o identificador.
    """
    for indice, tarefa in enumerate(tarefas):
        if tarefa.id == tarefa_atualizada.id:
            tarefas[indice] = tarefa_atualizada
            return

    raise TarefaNaoEncontradaError()
