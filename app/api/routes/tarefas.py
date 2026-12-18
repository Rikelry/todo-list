"""Rotas REST de gerenciamento de tarefas."""

from typing import Annotated

from fastapi import APIRouter, Path, Query, Response, status

from app.schemas.tarefa import (
    Tarefa,
    TarefaCreate,
    TarefaFiltros,
    TarefaListResponse,
    TarefaPatch,
    TarefaUpdate,
)
from app.services import tarefa as tarefa_service

router = APIRouter(prefix="/tarefas", tags=["tarefas"])

TarefaId = Annotated[int, Path(gt=0, description="Identificador único da tarefa")]
RESPOSTA_TAREFA_NAO_ENCONTRADA = {404: {"description": "Tarefa não encontrada"}}


@router.get("", response_model=TarefaListResponse, summary="Lista tarefas")
def listar_tarefas(filtros: Annotated[TarefaFiltros, Query()]) -> TarefaListResponse:
    """Lista tarefas com filtros, ordenação e paginação.

    Todos os filtros são opcionais e podem ser combinados na mesma consulta.

    Args:
        filtros: Filtros, ordenação e paginação validados pelo Pydantic e
            recebidos como parâmetros de consulta.

    Returns:
        TarefaListResponse: Metadados de paginação (incluindo o total de
        páginas) e as tarefas da página solicitada.

    Raises:
        RequestValidationError: Quando algum parâmetro é inválido, incluindo
            ``data_inicio`` posterior a ``data_fim`` (respondido como ``422``).
    """
    return tarefa_service.listar_tarefas(filtros)


@router.get(
    "/{tarefa_id}",
    response_model=Tarefa,
    summary="Consulta uma tarefa",
    responses=RESPOSTA_TAREFA_NAO_ENCONTRADA,
)
def buscar_tarefa(tarefa_id: TarefaId) -> Tarefa:
    """Consulta uma tarefa pelo identificador.

    Args:
        tarefa_id: Identificador único da tarefa.

    Returns:
        Tarefa: Tarefa encontrada.

    Raises:
        TarefaNaoEncontradaError: Quando a tarefa não existe, convertida pelo
            handler global em resposta ``404``.
    """
    return tarefa_service.buscar_tarefa(tarefa_id)


@router.post(
    "",
    response_model=Tarefa,
    status_code=status.HTTP_201_CREATED,
    summary="Cadastra uma tarefa",
)
def criar_tarefa(dados: TarefaCreate) -> Tarefa:
    """Cadastra uma nova tarefa.

    A tarefa é criada como pendente (``concluida=False``), com datas de
    criação e atualização preenchidas automaticamente.

    Args:
        dados: Dados validados de criação da tarefa.

    Returns:
        Tarefa: Tarefa criada, com identificador e datas gerados.
    """
    return tarefa_service.criar_tarefa(dados)


@router.put(
    "/{tarefa_id}",
    response_model=Tarefa,
    summary="Atualiza uma tarefa",
    responses=RESPOSTA_TAREFA_NAO_ENCONTRADA,
)
def atualizar_tarefa(tarefa_id: TarefaId, dados: TarefaUpdate) -> Tarefa:
    """Atualiza integralmente uma tarefa existente.

    A data de criação é preservada e a data de atualização é renovada.

    Args:
        tarefa_id: Identificador único da tarefa.
        dados: Dados completos da tarefa (substituição total).

    Returns:
        Tarefa: Tarefa atualizada.

    Raises:
        TarefaNaoEncontradaError: Quando a tarefa não existe, convertida pelo
            handler global em resposta ``404``.
    """
    return tarefa_service.atualizar_tarefa(tarefa_id, dados)


@router.patch(
    "/{tarefa_id}",
    response_model=Tarefa,
    summary="Atualiza parcialmente uma tarefa",
    responses=RESPOSTA_TAREFA_NAO_ENCONTRADA,
)
def atualizar_parcialmente_tarefa(tarefa_id: TarefaId, dados: TarefaPatch) -> Tarefa:
    """Atualiza apenas os campos informados de uma tarefa existente.

    Campos omitidos não são alterados. A data de criação é preservada e a
    data de atualização é renovada.

    Args:
        tarefa_id: Identificador único da tarefa.
        dados: Campos a alterar; exige ao menos um campo e rejeita ``null``
            em campos não anuláveis.

    Returns:
        Tarefa: Tarefa atualizada.

    Raises:
        TarefaNaoEncontradaError: Quando a tarefa não existe, convertida pelo
            handler global em resposta ``404``.
    """
    return tarefa_service.atualizar_parcialmente_tarefa(tarefa_id, dados)


@router.delete(
    "/{tarefa_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Exclui uma tarefa",
    responses=RESPOSTA_TAREFA_NAO_ENCONTRADA,
)
def excluir_tarefa(tarefa_id: TarefaId) -> Response:
    """Exclui fisicamente uma tarefa existente.

    Args:
        tarefa_id: Identificador único da tarefa.

    Returns:
        Response: Resposta vazia com status ``204``.

    Raises:
        TarefaNaoEncontradaError: Quando a tarefa não existe, convertida pelo
            handler global em resposta ``404``.
    """
    tarefa_service.excluir_tarefa(tarefa_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
