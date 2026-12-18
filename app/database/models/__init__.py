"""Modelos ORM da aplicação.

Importa os modelos para que o ``Base.metadata`` os conheça durante a geração
e execução de migrações do Alembic.
"""

from app.database.models.tarefa import TarefaModel

__all__ = ["TarefaModel"]
