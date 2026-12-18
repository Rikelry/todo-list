"""Configuração de logging da aplicação com o módulo nativo ``logging``."""

import logging
import logging.config
import os

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


def configure_logging(level: str | None = None) -> None:
    """Configura o logging padrão da aplicação.

    Define um handler de console no logger raiz com formato padronizado. O
    nível é obtido do argumento ``level`` ou, na ausência dele, da variável de
    ambiente ``LOG_LEVEL`` (padrão ``INFO``).

    Args:
        level: Nível de log desejado, como ``"DEBUG"`` ou ``"WARNING"``.
            Quando ``None``, usa ``LOG_LEVEL`` ou ``"INFO"``.

    Notes:
        A configuração usa ``disable_existing_loggers=False`` para não
        silenciar os loggers do Uvicorn e do Pytest. A partir da Etapa 3 o
        nível passará a ser fornecido por ``Settings`` (pydantic-settings),
        mantendo este mesmo comportamento externo.

    Examples:
        >>> configure_logging("DEBUG")  # doctest: +SKIP
    """
    nivel = (level or os.getenv("LOG_LEVEL", "INFO")).upper()
    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "padrao": {"format": LOG_FORMAT},
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "padrao",
                    "level": nivel,
                },
            },
            "root": {
                "level": nivel,
                "handlers": ["console"],
            },
        }
    )
