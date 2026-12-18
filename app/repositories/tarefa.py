"""Repositório de persistência das tarefas.

Concentra apenas consultas e operações de banco de dados. Regras de negócio,
validações de entrada e tratamento de recursos inexistentes pertencem aos
services. Todas as operações são isoladas pelo ``usuario_id`` proprietário.
"""

from datetime import UTC, datetime, time, timedelta

from sqlalchemy import asc, desc, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.database.models import TarefaModel
from app.schemas.tarefa import TarefaFiltros

_COLUNAS_ORDENACAO: dict[str, InstrumentedAttribute] = {
    "id": TarefaModel.id,
    "titulo": TarefaModel.titulo,
    "data_criacao": TarefaModel.data_criacao,
    "data_atualizacao": TarefaModel.data_atualizacao,
}


class TarefaRepository:
    """Operações de persistência para a tabela ``tarefas``.

    Args:
        sessao: Sessão assíncrona vinculada à transação da requisição.
    """

    def __init__(self, sessao: AsyncSession) -> None:
        """Inicializa o repositório com a sessão informada."""
        self._sessao = sessao

    async def criar(self, tarefa: TarefaModel) -> TarefaModel:
        """Insere uma nova tarefa no banco e obtém o identificador gerado.

        Args:
            tarefa: Modelo ORM a ser persistido, já com ``usuario_id``.

        Returns:
            TarefaModel: O mesmo modelo, com dados gerados pelo banco já
            carregados após o ``flush``.
        """
        self._sessao.add(tarefa)
        await self._sessao.flush()
        return tarefa

    async def buscar_por_id(
        self,
        tarefa_id: int,
        usuario_id: int,
    ) -> TarefaModel | None:
        """Busca uma tarefa pelo identificador e proprietário.

        Args:
            tarefa_id: Identificador único da tarefa.
            usuario_id: Identificador do usuário proprietário.

        Returns:
            TarefaModel | None: Modelo encontrado ou ``None`` quando não existe
            ou pertence a outro usuário.
        """
        consulta = select(TarefaModel).where(
            TarefaModel.id == tarefa_id,
            TarefaModel.usuario_id == usuario_id,
        )
        return (await self._sessao.execute(consulta)).scalar_one_or_none()

    async def listar(
        self,
        filtros: TarefaFiltros,
        usuario_id: int,
        deslocamento: int,
        limite: int,
    ) -> tuple[list[TarefaModel], int]:
        """Lista tarefas do usuário com filtros, ordenação e paginação.

        Args:
            filtros: Critérios de filtro e ordenação já validados.
            usuario_id: Identificador do usuário proprietário das tarefas.
            deslocamento: Quantidade de registros a ignorar (``OFFSET``).
            limite: Quantidade máxima de registros retornados (``LIMIT``).

        Returns:
            tuple[list[TarefaModel], int]: Itens da página solicitada e total
            de registros do usuário que atendem aos filtros, sem paginação.
        """
        condicoes = [
            TarefaModel.usuario_id == usuario_id,
            *self._montar_condicoes(filtros),
        ]

        consulta_total = select(func.count()).select_from(TarefaModel).where(*condicoes)
        total = (await self._sessao.execute(consulta_total)).scalar_one()

        coluna_ordenacao = _COLUNAS_ORDENACAO[filtros.ordenar_por]
        direcao = (
            desc(coluna_ordenacao) if filtros.ordem == "desc" else asc(coluna_ordenacao)
        )

        consulta = select(TarefaModel).where(*condicoes).order_by(direcao)
        if filtros.ordenar_por != "id":
            consulta = consulta.order_by(asc(TarefaModel.id))
        consulta = consulta.offset(deslocamento).limit(limite)

        resultado = await self._sessao.execute(consulta)
        itens = list(resultado.scalars().all())
        return itens, total

    async def salvar(self, tarefa: TarefaModel) -> TarefaModel:
        """Persiste alterações feitas em uma tarefa já gerenciada pela sessão.

        Args:
            tarefa: Modelo ORM com os campos alterados.

        Returns:
            TarefaModel: O mesmo modelo após o ``flush``.
        """
        await self._sessao.flush()
        return tarefa

    async def remover(self, tarefa: TarefaModel) -> None:
        """Remove fisicamente uma tarefa do banco.

        Args:
            tarefa: Modelo ORM gerenciado pela sessão.
        """
        await self._sessao.delete(tarefa)
        await self._sessao.flush()

    def _montar_condicoes(self, filtros: TarefaFiltros) -> list[object]:
        """Monta as cláusulas SQL correspondentes aos filtros informados.

        Args:
            filtros: Critérios de filtro validados.

        Returns:
            list[object]: Lista de condições SQLAlchemy combináveis por ``AND``.

        Notes:
            A busca por título e a comparação de tag são case-insensitive e
            tratam os valores como texto literal, preservando a semântica da
            listagem anterior em memória. O período de datas é inclusivo por
            dia calendário UTC.
        """
        condicoes: list[object] = []

        if filtros.concluida is not None:
            condicoes.append(TarefaModel.concluida == filtros.concluida)

        if filtros.tag is not None:
            tag = func.unnest(TarefaModel.tags).column_valued("tag")
            condicoes.append(
                exists(select(tag).where(func.lower(tag) == filtros.tag.casefold()))
            )

        if filtros.titulo is not None:
            condicoes.append(
                func.strpos(
                    func.lower(TarefaModel.titulo),
                    filtros.titulo.casefold(),
                )
                > 0
            )

        if filtros.data_inicio is not None:
            inicio = datetime.combine(filtros.data_inicio, time.min, tzinfo=UTC)
            condicoes.append(TarefaModel.data_criacao >= inicio)

        if filtros.data_fim is not None:
            dia_seguinte = filtros.data_fim + timedelta(days=1)
            fim = datetime.combine(dia_seguinte, time.min, tzinfo=UTC)
            condicoes.append(TarefaModel.data_criacao < fim)

        return condicoes
