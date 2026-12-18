"""Regras de negócio das tarefas com persistência em PostgreSQL.

Os services orquestram o repositório, delimitam transações e sinalizam erros
de domínio. Toda consulta SQL fica restrita à camada de repositórios.
"""

import math
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import TarefaNaoEncontradaError
from app.database.models import TarefaModel
from app.repositories.tarefa import TarefaRepository
from app.schemas.tarefa import (
    Tarefa,
    TarefaCreate,
    TarefaFiltros,
    TarefaListResponse,
    TarefaPatch,
    TarefaUpdate,
)


async def listar_tarefas(
    sessao: AsyncSession,
    filtros: TarefaFiltros,
) -> TarefaListResponse:
    """Lista tarefas aplicando filtros, ordenação e paginação.

    Os filtros são combinados pelo repositório; o service calcula o
    deslocamento e o total de páginas e converte os modelos ORM em schemas de
    resposta.

    Args:
        sessao: Sessão assíncrona da requisição.
        filtros: Filtros, ordenação e paginação já validados.

    Returns:
        TarefaListResponse: Metadados de paginação e tarefas da página.
    """
    repositorio = TarefaRepository(sessao)
    deslocamento = (filtros.pagina - 1) * filtros.limite

    async with sessao.begin():
        modelos, total = await repositorio.listar(
            filtros,
            deslocamento,
            filtros.limite,
        )

    return TarefaListResponse(
        pagina=filtros.pagina,
        limite=filtros.limite,
        total=total,
        total_paginas=_calcular_total_paginas(total, filtros.limite),
        tarefas=[Tarefa.model_validate(modelo) for modelo in modelos],
    )


async def buscar_tarefa(sessao: AsyncSession, tarefa_id: int) -> Tarefa:
    """Busca uma tarefa pelo identificador.

    Args:
        sessao: Sessão assíncrona da requisição.
        tarefa_id: Identificador único da tarefa.

    Returns:
        Tarefa: Tarefa encontrada.

    Raises:
        TarefaNaoEncontradaError: Quando a tarefa não existe.
    """
    repositorio = TarefaRepository(sessao)

    async with sessao.begin():
        modelo = await _buscar_modelo_ou_erro(repositorio, tarefa_id)

    return Tarefa.model_validate(modelo)


async def criar_tarefa(sessao: AsyncSession, dados: TarefaCreate) -> Tarefa:
    """Cadastra uma nova tarefa pendente no banco de dados.

    Args:
        sessao: Sessão assíncrona da requisição.
        dados: Dados validados de criação da tarefa.

    Returns:
        Tarefa: Tarefa recém-cadastrada, com identificador e datas gerados.

    Notes:
        A transação é confirmada ao final do bloco ``async with``. Em caso de
        erro, o ``rollback`` é feito automaticamente.
    """
    agora = datetime.now(UTC)
    modelo = TarefaModel(
        titulo=dados.titulo,
        descricao=dados.descricao,
        concluida=False,
        tags=list(dados.tags),
        data_criacao=agora,
        data_atualizacao=agora,
    )
    repositorio = TarefaRepository(sessao)

    async with sessao.begin():
        modelo = await repositorio.criar(modelo)

    return Tarefa.model_validate(modelo)


async def atualizar_tarefa(
    sessao: AsyncSession,
    tarefa_id: int,
    dados: TarefaUpdate,
) -> Tarefa:
    """Atualiza integralmente uma tarefa existente (PUT).

    Substitui os dados editáveis pela versão enviada, preserva a data de
    criação e renova a data de atualização.

    Args:
        sessao: Sessão assíncrona da requisição.
        tarefa_id: Identificador único da tarefa.
        dados: Dados completos da tarefa.

    Returns:
        Tarefa: Tarefa atualizada.

    Raises:
        TarefaNaoEncontradaError: Quando a tarefa não existe.
    """
    repositorio = TarefaRepository(sessao)

    async with sessao.begin():
        modelo = await _buscar_modelo_ou_erro(repositorio, tarefa_id)
        modelo.titulo = dados.titulo
        modelo.descricao = dados.descricao
        modelo.concluida = dados.concluida
        modelo.tags = list(dados.tags)
        modelo.data_atualizacao = datetime.now(UTC)
        await repositorio.salvar(modelo)

    return Tarefa.model_validate(modelo)


async def atualizar_parcialmente_tarefa(
    sessao: AsyncSession,
    tarefa_id: int,
    dados: TarefaPatch,
) -> Tarefa:
    """Atualiza apenas os campos informados de uma tarefa existente (PATCH).

    Campos omitidos permanecem inalterados. A data de criação é preservada e a
    data de atualização é renovada.

    Args:
        sessao: Sessão assíncrona da requisição.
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
    alteracoes = dados.model_dump(exclude_unset=True)
    repositorio = TarefaRepository(sessao)

    async with sessao.begin():
        modelo = await _buscar_modelo_ou_erro(repositorio, tarefa_id)
        for campo, valor in alteracoes.items():
            setattr(modelo, campo, valor)
        modelo.data_atualizacao = datetime.now(UTC)
        await repositorio.salvar(modelo)

    return Tarefa.model_validate(modelo)


async def excluir_tarefa(sessao: AsyncSession, tarefa_id: int) -> None:
    """Exclui fisicamente uma tarefa existente.

    Args:
        sessao: Sessão assíncrona da requisição.
        tarefa_id: Identificador único da tarefa.

    Raises:
        TarefaNaoEncontradaError: Quando a tarefa não existe.
    """
    repositorio = TarefaRepository(sessao)

    async with sessao.begin():
        modelo = await _buscar_modelo_ou_erro(repositorio, tarefa_id)
        await repositorio.remover(modelo)


async def _buscar_modelo_ou_erro(
    repositorio: TarefaRepository,
    tarefa_id: int,
) -> TarefaModel:
    """Obtém o modelo ORM ou levanta o erro de domínio de recurso inexistente.

    Args:
        repositorio: Repositório de tarefas da requisição.
        tarefa_id: Identificador único da tarefa.

    Returns:
        TarefaModel: Modelo encontrado.

    Raises:
        TarefaNaoEncontradaError: Quando o repositório não encontra a tarefa.
    """
    modelo = await repositorio.buscar_por_id(tarefa_id)
    if modelo is None:
        raise TarefaNaoEncontradaError()
    return modelo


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
