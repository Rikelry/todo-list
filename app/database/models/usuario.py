"""Modelo ORM de usuários da aplicação."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class UsuarioModel(Base):
    """Representa um usuário na tabela ``usuarios``.

    Attributes:
        id: Identificador único gerado pelo banco.
        email: E-mail único, normalizado em minúsculas no service.
        senha_hash: Hash Argon2id da senha; nunca a senha em texto puro.
        ativo: Indica se o usuário pode autenticar-se.
        data_criacao: Instante de criação com timezone (UTC).
        data_atualizacao: Instante da última atualização com timezone (UTC).
    """

    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    senha_hash: Mapped[str] = mapped_column(Text, nullable=False)
    ativo: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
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
