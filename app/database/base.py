"""Base declarativa do SQLAlchemy e convenção de nomes de constraints."""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Base declarativa comum a todos os modelos ORM.

    Define a convenção de nomes usada nas constraints para manter as
    migrações do Alembic previsíveis e consistentes.

    Attributes:
        metadata: Metadados do SQLAlchemy com a convenção de nomes aplicada.
    """

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
