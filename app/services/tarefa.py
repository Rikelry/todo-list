"""Regras de negócio das tarefas.

Nesta etapa o armazenamento é mantido em memória, no escopo do módulo. A
partir da Etapa 3 os dados passarão a ser persistidos em PostgreSQL com
SQLAlchemy assíncrono, preservando as regras implementadas aqui.
"""

from datetime import date, datetime

from app.core.exceptions import TarefaNaoEncontradaError
from app.schemas.tarefa import Tarefa, TarefaCreate, TarefaListResponse, TarefaUpdate

# ARMAZENAMENTO EM MEMÓRIA (substituído por PostgreSQL na Etapa 3)
tarefas: list[Tarefa] = []
proximo_id = 1


def listar_tarefas(
    concluida: bool | None = None,
    tag: str | None = None,
    titulo: str | None = None,
    ordenar_por: str = "id",
    ordem: str = "asc",
    pagina: int = 1,
    limite: int = 10,
    data_inicio: date | None = None,
    data_fim: date | None = None,
) -> TarefaListResponse:
    """Lista tarefas aplicando filtros, ordenação e paginação.

    Os filtros são combinados entre si: primeiro aplica-se cada critério
    informado, depois ordena-se o resultado e, por fim, recorta-se a página
    solicitada.

    Args:
        concluida: Quando informado, mantém apenas tarefas com essa situação.
        tag: Quando informado, mantém tarefas que possuam a tag, sem
            diferenciar maiúsculas de minúsculas.
        titulo: Quando informado, mantém tarefas cujo título contenha o trecho,
            sem diferenciar maiúsculas de minúsculas.
        ordenar_por: Nome do atributo usado na ordenação.
        ordem: ``"asc"`` para crescente ou ``"desc"`` para decrescente.
        pagina: Número da página, iniciando em ``1``.
        limite: Quantidade máxima de tarefas por página.
        data_inicio: Data mínima de criação das tarefas.
        data_fim: Data máxima de criação das tarefas.

    Returns:
        TarefaListResponse: Metadados de paginação e tarefas da página.

    Notes:
        A paginação é calculada sobre a lista já filtrada e ordenada, com
        deslocamento ``(pagina - 1) * limite``.
    """
    resultado = tarefas.copy()

    # FILTRO POR SITUAÇÃO
    if concluida is not None:
        resultado = [tarefa for tarefa in resultado if tarefa.concluida == concluida]

    # FILTRO POR TAG
    if tag is not None:
        resultado = [
            tarefa
            for tarefa in resultado
            if any(tag.casefold() == item.casefold() for item in tarefa.tags)
        ]

    # FILTRO POR TÍTULO
    if titulo is not None:
        resultado = [
            tarefa
            for tarefa in resultado
            if titulo.casefold() in tarefa.titulo.casefold()
        ]

    # FILTRO POR PERÍODO
    if data_inicio is not None:
        resultado = [
            tarefa for tarefa in resultado if tarefa.data_criacao.date() >= data_inicio
        ]

    if data_fim is not None:
        resultado = [
            tarefa for tarefa in resultado if tarefa.data_criacao.date() <= data_fim
        ]

    # ORDENAÇÃO
    resultado.sort(
        key=lambda tarefa: getattr(tarefa, ordenar_por),
        reverse=(ordem == "desc"),
    )

    # PAGINAÇÃO
    total = len(resultado)

    inicio = (pagina - 1) * limite
    fim = inicio + limite

    tarefas_paginadas = resultado[inicio:fim]

    return TarefaListResponse(
        pagina=pagina,
        limite=limite,
        total=total,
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
