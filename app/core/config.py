"""Configurações da aplicação carregadas de variáveis de ambiente.

As configurações são instanciadas de forma preguiçosa por
:func:`get_settings`, evitando conexões ou leitura obrigatória do arquivo
``.env`` durante importações de módulos, testes unitários e geração de
documentação.
"""

import logging
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DRIVER_POSTGRES_ASYNC = "postgresql+psycopg://"
_NIVEIS_LOG_VALIDOS = frozenset(logging.getLevelNamesMapping())


class Settings(BaseSettings):
    """Configurações da aplicação.

    Attributes:
        environment: Nome do ambiente de execução (padrão ``"development"``).
        log_level: Nível de logging da aplicação (padrão ``"INFO"``).
        database_url: URL SQLAlchemy assíncrona do PostgreSQL, usando o driver
            ``postgresql+psycopg://``.

    Raises:
        ValidationError: Quando ``DATABASE_URL`` está ausente, não usa o driver
            assíncrono esperado ou ``LOG_LEVEL`` é inválido.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    environment: str = "development"
    log_level: str = "INFO"
    database_url: str = Field(..., min_length=1)

    @field_validator("log_level")
    @classmethod
    def normalizar_log_level(cls, valor: str) -> str:
        """Valida e normaliza o nível de logging para maiúsculas.

        Args:
            valor: Nível informado na variável de ambiente ``LOG_LEVEL``.

        Returns:
            str: Nível normalizado em maiúsculas.

        Raises:
            ValueError: Quando o nível não é reconhecido pelo módulo ``logging``.
        """
        nivel = valor.strip().upper()
        if nivel not in _NIVEIS_LOG_VALIDOS:
            raise ValueError(f"Nível de logging inválido: {valor}")
        return nivel

    @field_validator("database_url")
    @classmethod
    def validar_database_url(cls, valor: str) -> str:
        """Valida que a URL usa o driver PostgreSQL assíncrono esperado.

        Args:
            valor: URL informada em ``DATABASE_URL``.

        Returns:
            str: URL sem espaços nas extremidades.

        Raises:
            ValueError: Quando a URL não começa com
                ``postgresql+psycopg://``.
        """
        url = valor.strip()
        if not url.startswith(_DRIVER_POSTGRES_ASYNC):
            raise ValueError(
                f"DATABASE_URL deve usar o driver assíncrono {_DRIVER_POSTGRES_ASYNC}"
            )
        return url


@lru_cache
def get_settings() -> Settings:
    """Retorna a instância única de configurações da aplicação.

    Returns:
        Settings: Configurações carregadas do ambiente e do arquivo ``.env``.

    Notes:
        O cache pode ser limpo em testes com
        ``get_settings.cache_clear()``.
    """
    return Settings()
