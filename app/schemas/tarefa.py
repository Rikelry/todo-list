"""Schemas Pydantic das tarefas.

Define os contratos de entrada (criação, atualização total, atualização
parcial e filtros de consulta) e de saída (tarefa e página de tarefas) da API.
"""

from datetime import date, datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.base import PatchSchema


class TarefaBase(BaseModel):
    """Campos editáveis comuns a criação e atualização total de tarefas.

    Attributes:
        titulo: Título da tarefa (1 a 100 caracteres).
        descricao: Descrição opcional (até 500 caracteres; padrão vazio).
        tags: Etiquetas associadas à tarefa (padrão lista vazia).
    """

    model_config = ConfigDict(extra="forbid")

    titulo: str = Field(min_length=1, max_length=100)
    descricao: str = Field(default="", max_length=500)
    tags: list[str] = Field(default_factory=list)


class TarefaCreate(TarefaBase):
    """Dados de entrada para cadastro de uma tarefa.

    Examples:
        >>> TarefaCreate(titulo="Estudar Pytest").model_dump()
        {'titulo': 'Estudar Pytest', 'descricao': '', 'tags': []}
    """


class TarefaUpdate(TarefaBase):
    """Dados de entrada para atualização total de uma tarefa (PUT).

    Attributes:
        concluida: Situação final da tarefa.
    """

    concluida: bool


class TarefaPatch(PatchSchema):
    """Dados de entrada para atualização parcial de uma tarefa (PATCH).

    Todos os campos são opcionais: apenas os campos enviados são alterados.
    Valores explicitamente nulos são rejeitados, pois nenhum campo de tarefa
    é anulável nesta etapa.

    Attributes:
        titulo: Novo título (1 a 100 caracteres).
        descricao: Nova descrição (até 500 caracteres).
        concluida: Nova situação da tarefa.
        tags: Nova lista de tags.

    Examples:
        >>> TarefaPatch(concluida=True).model_dump(exclude_unset=True)
        {'concluida': True}
    """

    titulo: str | None = Field(default=None, min_length=1, max_length=100)
    descricao: str | None = Field(default=None, max_length=500)
    concluida: bool | None = None
    tags: list[str] | None = None


class Tarefa(BaseModel):
    """Representação de uma tarefa retornada pela API.

    Attributes:
        id: Identificador único.
        titulo: Título da tarefa.
        descricao: Descrição da tarefa.
        concluida: Situação da tarefa.
        tags: Etiquetas associadas.
        data_criacao: Data e hora de criação.
        data_atualizacao: Data e hora da última atualização.

    Notes:
        ``from_attributes=True`` prepara o schema para validar diretamente
        instâncias de modelos SQLAlchemy a partir da Etapa 3.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    titulo: str
    descricao: str
    concluida: bool = False
    tags: list[str] = Field(default_factory=list)
    data_criacao: datetime
    data_atualizacao: datetime


class TarefaFiltros(BaseModel):
    """Parâmetros de consulta de ``GET /tarefas``.

    Agrupa filtros, ordenação e paginação em um único schema validado pelo
    Pydantic e exposto pelo FastAPI como parâmetros de query.

    Attributes:
        concluida: Filtra pela situação da tarefa.
        tag: Filtra por tag, sem diferenciar maiúsculas de minúsculas.
        titulo: Busca por trecho do título, sem diferenciar maiúsculas de
            minúsculas.
        ordenar_por: Campo usado na ordenação.
        ordem: Direção da ordenação (``"asc"`` ou ``"desc"``).
        pagina: Número da página (a partir de 1).
        limite: Tamanho da página (1 a 100).
        data_inicio: Data mínima de criação.
        data_fim: Data máxima de criação.

    Raises:
        ValidationError: Quando ``data_inicio`` é posterior a ``data_fim`` ou
            algum campo possui valor inválido, resultando em ``422`` na API.
    """

    concluida: bool | None = None
    tag: str | None = None
    titulo: str | None = None
    ordenar_por: Literal["id", "titulo", "data_criacao", "data_atualizacao"] = "id"
    ordem: Literal["asc", "desc"] = "asc"
    pagina: int = Field(default=1, ge=1)
    limite: int = Field(default=10, ge=1, le=100)
    data_inicio: date | None = None
    data_fim: date | None = None

    @model_validator(mode="after")
    def validar_periodo(self) -> Self:
        """Garante que o período de datas é coerente.

        Returns:
            TarefaFiltros: A própria instância, quando válida.

        Raises:
            ValueError: Quando ``data_inicio`` é posterior a ``data_fim``.
        """
        if (
            self.data_inicio is not None
            and self.data_fim is not None
            and self.data_inicio > self.data_fim
        ):
            raise ValueError("data_inicio não pode ser posterior a data_fim")

        return self


class TarefaListResponse(BaseModel):
    """Resposta paginada da listagem de tarefas.

    Attributes:
        pagina: Número da página retornada.
        limite: Tamanho da página solicitado.
        total: Total de tarefas que atendem aos filtros.
        total_paginas: Número total de páginas (0 quando não há tarefas).
        tarefas: Tarefas da página atual.
    """

    pagina: int
    limite: int
    total: int
    total_paginas: int
    tarefas: list[Tarefa]
