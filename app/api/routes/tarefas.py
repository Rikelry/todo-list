"""Rotas REST de gerenciamento de tarefas."""

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Path, Query, Response, status

from app.schemas.tarefa import Tarefa, TarefaCreate, TarefaListResponse, TarefaUpdate
from app.services import tarefa as tarefa_service

router = APIRouter(prefix="/tarefas", tags=["tarefas"])

TarefaId = Annotated[int, Path(gt=0, description="Identificador único da tarefa")]
RESPOSTA_TAREFA_NAO_ENCONTRADA = {404: {"description": "Tarefa não encontrada"}}


@router.get("", response_model=TarefaListResponse, summary="Lista tarefas")
def listar_tarefas(
    concluida: bool | None = None,
    tag: str | None = None,
    titulo: str | None = None,
    ordenar_por: Literal["id", "titulo", "data_criacao", "data_atualizacao"] = Query(
        default="id"
    ),
    ordem: Literal["asc", "desc"] = Query(default="asc"),
    pagina: int = Query(default=1, ge=1),
    limite: int = Query(default=10, ge=1, le=100),
    data_inicio: date | None = None,
    data_fim: date | None = None,
) -> TarefaListResponse:
    """Lista tarefas com filtros, ordenação e paginação.

    Todos os filtros são opcionais e podem ser combinados na mesma consulta.

    Args:
        concluida: Filtra pela situação da tarefa (concluída ou pendente).
        tag: Filtra tarefas que possuam a tag informada, sem diferenciar
            maiúsculas de minúsculas.
        titulo: Busca tarefas cujo título contenha o trecho informado, sem
            diferenciar maiúsculas de minúsculas.
        ordenar_por: Campo utilizado para ordenar os resultados.
        ordem: Direção da ordenação (``"asc"`` ou ``"desc"``).
        pagina: Número da página, iniciando em ``1``.
        limite: Quantidade máxima de tarefas por página (1 a 100).
        data_inicio: Data mínima de criação das tarefas.
        data_fim: Data máxima de criação das tarefas.

    Returns:
        TarefaListResponse: Metadados de paginação e lista de tarefas da página
        solicitada.

    Raises:
        RequestValidationError: Quando algum parâmetro possui valor inválido
            (respondido como ``422``).
    """
    return tarefa_service.listar_tarefas(
        concluida=concluida,
        tag=tag,
        titulo=titulo,
        ordenar_por=ordenar_por,
        ordem=ordem,
        pagina=pagina,
        limite=limite,
        data_inicio=data_inicio,
        data_fim=data_fim,
    )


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
