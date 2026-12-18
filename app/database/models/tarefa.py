"""Modelo ORM das tarefas persistidas em PostgreSQL."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class TarefaModel(Base):
    """Representa uma tarefa na tabela ``tarefas``.

    Attributes:
        id: Identificador único gerado pelo banco.
        usuario_id: Usuário proprietário da tarefa.
        titulo: Título da tarefa (até 100 caracteres).
        descricao: Descrição da tarefa (até 500 caracteres; padrão vazio).
        concluida: Situação da tarefa (padrão ``False``).
        tags: Lista de etiquetas armazenada como ``text[]``.
        data_criacao: Instante de criação com timezone (UTC).
        data_atualizacao: Instante da última atualização com timezone (UTC).

    Notes:
        Os defaults de servidor mantêm a integridade mesmo em inserções que não
        informem explicitamente esses valores. O service preenche as datas com
        ``datetime.now(UTC)`` para manter respostas e ordenação previsíveis.
    """

    __tablename__ = "tarefas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    titulo: Mapped[str] = mapped_column(String(100), nullable=False)
    descricao: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        default="",
        server_default=text("''"),
    )
    concluida: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    tags: Mapped[list[str]] = mapped_column(
        ARRAY(Text),
        nullable=False,
        default=list,
        server_default=text("'{}'::text[]"),
    )
    data_criacao: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    data_atualizacao: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
