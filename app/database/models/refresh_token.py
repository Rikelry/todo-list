"""Modelo ORM de Refresh Tokens persistidos como hash SHA-256."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class RefreshTokenModel(Base):
    """Representa um Refresh Token na tabela ``refresh_tokens``.

    Attributes:
        id: Identificador único gerado pelo banco.
        usuario_id: Usuário proprietário do token.
        token_hash: Hash SHA-256 hexadecimal do Refresh Token; nunca o token
            em texto puro.
        data_expiracao: Instante de expiração do token com timezone (UTC).
        revogado_em: Instante da revogação, ou ``None`` se ainda ativo.
        data_criacao: Instante de criação com timezone (UTC).
    """

    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
    )
    data_expiracao: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    revogado_em: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    data_criacao: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
