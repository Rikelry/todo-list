"""Adiciona o proprietário ``usuario_id`` às tarefas.

Revision ID: 0003_usuario_id_tarefas
Revises: 0002_usuarios_refresh_tokens
Create Date: 2026-12-18 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_usuario_id_tarefas"
down_revision: str | Sequence[str] | None = "0002_usuarios_refresh_tokens"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Adiciona ``usuario_id``, FK e índice na tabela ``tarefas``.

    Raises:
        RuntimeError: Quando já existem tarefas sem proprietário. Nesse caso a
            migração é abortada de forma transacional, sem apagar dados; o
            banco de desenvolvimento descartável deve ser recriado manualmente.
    """
    total_tarefas = (
        op.get_bind().execute(sa.text("SELECT count(*) FROM tarefas")).scalar_one()
    )
    if total_tarefas:
        raise RuntimeError(
            "A tabela tarefas contém registros sem usuário proprietário. "
            "Recrie manualmente o banco de desenvolvimento descartável antes "
            "de aplicar esta migração; nenhum dado foi removido."
        )

    op.add_column(
        "tarefas",
        sa.Column("usuario_id", sa.Integer(), nullable=False),
    )
    op.create_foreign_key(
        "fk_tarefas_usuario_id_usuarios",
        "tarefas",
        "usuarios",
        ["usuario_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(
        "ix_tarefas_usuario_id",
        "tarefas",
        ["usuario_id"],
        unique=False,
    )


def downgrade() -> None:
    """Remove FK, índice e coluna ``usuario_id`` da tabela ``tarefas``."""
    op.drop_index("ix_tarefas_usuario_id", table_name="tarefas")
    op.drop_constraint(
        "fk_tarefas_usuario_id_usuarios",
        "tarefas",
        type_="foreignkey",
    )
    op.drop_column("tarefas", "usuario_id")
