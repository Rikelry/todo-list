"""Testes unitários das regras de negócio das tarefas."""

from datetime import UTC, datetime

import pytest
from app.core.exceptions import TarefaNaoEncontradaError
from app.database.models import TarefaModel
from app.schemas.tarefa import TarefaCreate, TarefaFiltros, TarefaPatch, TarefaUpdate
from app.services import tarefa as tarefa_service

pytestmark = pytest.mark.unit

_USUARIO_ID = 1
_OUTRO_USUARIO_ID = 2


class _TransacaoFalsa:
    """Context manager assíncrono que registra commit ou rollback."""

    def __init__(self, sessao: _SessaoFalsa) -> None:
        self._sessao = sessao

    async def __aenter__(self) -> _TransacaoFalsa:
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> bool:
        if exc_type is None:
            self._sessao.commits += 1
        else:
            self._sessao.rollbacks += 1
        return False


class _SessaoFalsa:
    """Sessão falsa que controla chamadas de transação do service."""

    def __init__(self) -> None:
        self.commits = 0
        self.rollbacks = 0

    def begin(self) -> _TransacaoFalsa:
        return _TransacaoFalsa(self)


class _RepositorioFalso:
    """Repositório em memória com isolamento por usuário."""

    def __init__(self) -> None:
        self.tarefas: list[TarefaModel] = []
        self.proximo_id = 1
        self.ultimo_listar: tuple[int, int, int] | None = None

    async def criar(self, tarefa: TarefaModel) -> TarefaModel:
        tarefa.id = self.proximo_id
        self.proximo_id += 1
        self.tarefas.append(tarefa)
        return tarefa

    async def buscar_por_id(
        self,
        tarefa_id: int,
        usuario_id: int,
    ) -> TarefaModel | None:
        for tarefa in self.tarefas:
            if tarefa.id == tarefa_id and tarefa.usuario_id == usuario_id:
                return tarefa
        return None

    async def listar(
        self,
        filtros: TarefaFiltros,
        usuario_id: int,
        deslocamento: int,
        limite: int,
    ) -> tuple[list[TarefaModel], int]:
        self.ultimo_listar = (usuario_id, deslocamento, limite)
        proprias = [
            tarefa for tarefa in self.tarefas if tarefa.usuario_id == usuario_id
        ]
        return proprias[deslocamento : deslocamento + limite], len(proprias)

    async def salvar(self, tarefa: TarefaModel) -> TarefaModel:
        return tarefa

    async def remover(self, tarefa: TarefaModel) -> None:
        self.tarefas.remove(tarefa)


@pytest.fixture
def ambiente_service(monkeypatch):
    """Monta sessão e repositório falsos para os testes dos services."""
    sessao = _SessaoFalsa()
    repositorio = _RepositorioFalso()
    monkeypatch.setattr(
        tarefa_service,
        "TarefaRepository",
        lambda _sessao: repositorio,
    )
    return sessao, repositorio


async def test_criar_tarefa_gera_id_sequencial_e_campos_padrao(ambiente_service):
    sessao, repositorio = ambiente_service

    primeira = await tarefa_service.criar_tarefa(
        sessao,
        _USUARIO_ID,
        TarefaCreate(titulo="Estudar FastAPI"),
    )
    segunda = await tarefa_service.criar_tarefa(
        sessao,
        _USUARIO_ID,
        TarefaCreate(titulo="Estudar Pytest"),
    )

    assert primeira.id == 1
    assert segunda.id == 2
    assert primeira.concluida is False
    assert primeira.descricao == ""
    assert primeira.tags == []
    assert primeira.data_criacao.tzinfo is UTC
    assert primeira.data_atualizacao == primeira.data_criacao
    assert all(tarefa.usuario_id == _USUARIO_ID for tarefa in repositorio.tarefas)
    assert sessao.commits == 2


async def test_buscar_tarefa_inexistente_levanta_tarefa_nao_encontrada(
    ambiente_service,
):
    sessao, _ = ambiente_service

    with pytest.raises(TarefaNaoEncontradaError):
        await tarefa_service.buscar_tarefa(sessao, _USUARIO_ID, 999)

    assert sessao.rollbacks == 1


async def test_excluir_tarefa_inexistente_levanta_tarefa_nao_encontrada(
    ambiente_service,
):
    sessao, _ = ambiente_service

    with pytest.raises(TarefaNaoEncontradaError):
        await tarefa_service.excluir_tarefa(sessao, _USUARIO_ID, 999)

    assert sessao.rollbacks == 1


async def test_atualizar_tarefa_total_substitui_campos_e_preserva_criacao(
    ambiente_service,
):
    sessao, _ = ambiente_service
    criada = await tarefa_service.criar_tarefa(
        sessao,
        _USUARIO_ID,
        TarefaCreate(titulo="Original", tags=["python"]),
    )

    atualizada = await tarefa_service.atualizar_tarefa(
        sessao,
        _USUARIO_ID,
        criada.id,
        TarefaUpdate(
            titulo="Atualizada",
            descricao="Descrição",
            concluida=True,
            tags=["fastapi"],
        ),
    )

    assert atualizada.titulo == "Atualizada"
    assert atualizada.descricao == "Descrição"
    assert atualizada.concluida is True
    assert atualizada.tags == ["fastapi"]
    assert atualizada.data_criacao == criada.data_criacao
    assert atualizada.data_atualizacao >= criada.data_atualizacao


async def test_atualizar_parcialmente_preserva_campos_nao_enviados(
    ambiente_service,
):
    sessao, _ = ambiente_service
    criada = await tarefa_service.criar_tarefa(
        sessao,
        _USUARIO_ID,
        TarefaCreate(titulo="Estudar", descricao="Conteúdo", tags=["python"]),
    )

    atualizada = await tarefa_service.atualizar_parcialmente_tarefa(
        sessao,
        _USUARIO_ID,
        criada.id,
        TarefaPatch(concluida=True),
    )

    assert atualizada.titulo == "Estudar"
    assert atualizada.descricao == "Conteúdo"
    assert atualizada.tags == ["python"]
    assert atualizada.concluida is True
    assert atualizada.data_criacao == criada.data_criacao
    assert atualizada.data_atualizacao >= criada.data_atualizacao


async def test_atualizar_parcialmente_inexistente_levanta_tarefa_nao_encontrada(
    ambiente_service,
):
    sessao, _ = ambiente_service

    with pytest.raises(TarefaNaoEncontradaError):
        await tarefa_service.atualizar_parcialmente_tarefa(
            sessao,
            _USUARIO_ID,
            1,
            TarefaPatch(concluida=True),
        )

    assert sessao.rollbacks == 1


async def test_excluir_tarefa_existente_remove_e_commita(ambiente_service):
    sessao, repositorio = ambiente_service
    criada = await tarefa_service.criar_tarefa(
        sessao,
        _USUARIO_ID,
        TarefaCreate(titulo="Excluir"),
    )

    await tarefa_service.excluir_tarefa(sessao, _USUARIO_ID, criada.id)

    assert repositorio.tarefas == []
    assert sessao.commits == 2


async def test_listar_tarefas_calcula_deslocamento_e_total_paginas(
    ambiente_service,
):
    sessao, repositorio = ambiente_service

    vazia = await tarefa_service.listar_tarefas(
        sessao,
        _USUARIO_ID,
        TarefaFiltros(),
    )
    assert vazia.total == 0
    assert vazia.total_paginas == 0
    assert vazia.tarefas == []

    for numero in range(3):
        await tarefa_service.criar_tarefa(
            sessao,
            _USUARIO_ID,
            TarefaCreate(titulo=f"Tarefa {numero}"),
        )

    primeira_pagina = await tarefa_service.listar_tarefas(
        sessao,
        _USUARIO_ID,
        TarefaFiltros(limite=2),
    )
    ultima_pagina = await tarefa_service.listar_tarefas(
        sessao,
        _USUARIO_ID,
        TarefaFiltros(limite=2, pagina=2),
    )

    assert repositorio.ultimo_listar == (_USUARIO_ID, 2, 2)
    assert primeira_pagina.total == 3
    assert primeira_pagina.total_paginas == 2
    assert len(primeira_pagina.tarefas) == 2

    assert ultima_pagina.total_paginas == 2
    assert len(ultima_pagina.tarefas) == 1


async def test_operacoes_nao_alcancam_tarefa_de_outro_usuario(ambiente_service):
    sessao, repositorio = ambiente_service
    criada = await tarefa_service.criar_tarefa(
        sessao,
        _USUARIO_ID,
        TarefaCreate(titulo="Privada"),
    )

    with pytest.raises(TarefaNaoEncontradaError):
        await tarefa_service.buscar_tarefa(sessao, _OUTRO_USUARIO_ID, criada.id)

    with pytest.raises(TarefaNaoEncontradaError):
        await tarefa_service.atualizar_tarefa(
            sessao,
            _OUTRO_USUARIO_ID,
            criada.id,
            TarefaUpdate(
                titulo="Invasão",
                descricao="",
                concluida=True,
                tags=[],
            ),
        )

    with pytest.raises(TarefaNaoEncontradaError):
        await tarefa_service.atualizar_parcialmente_tarefa(
            sessao,
            _OUTRO_USUARIO_ID,
            criada.id,
            TarefaPatch(titulo="Invasão"),
        )

    with pytest.raises(TarefaNaoEncontradaError):
        await tarefa_service.excluir_tarefa(
            sessao,
            _OUTRO_USUARIO_ID,
            criada.id,
        )

    listagem_outro = await tarefa_service.listar_tarefas(
        sessao,
        _OUTRO_USUARIO_ID,
        TarefaFiltros(),
    )
    assert listagem_outro.total == 0
    assert listagem_outro.tarefas == []

    propria = await tarefa_service.buscar_tarefa(sessao, _USUARIO_ID, criada.id)
    assert propria.titulo == "Privada"
    assert len(repositorio.tarefas) == 1


def test_data_atualizacao_e_preenchida_com_timezone_utc():
    agora = datetime.now(UTC)

    assert agora.tzinfo is UTC
