"""Configurações da aplicação carregadas de variáveis de ambiente.

As configurações são instanciadas de forma preguiçosa por
:func:`get_settings`, evitando conexões ou leitura obrigatória do arquivo
``.env`` durante importações de módulos, testes unitários e geração de
documentação.
"""

import logging
from functools import lru_cache
from typing import Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DRIVER_POSTGRES_ASYNC = "postgresql+psycopg://"
_NIVEIS_LOG_VALIDOS = frozenset(logging.getLevelNamesMapping())
_ALGORITMOS_JWT_PERMITIDOS = frozenset({"HS256", "HS384", "HS512"})
_TAMANHO_MINIMO_SECRET_KEY = 32
_SECRET_KEYS_EXEMPLO = frozenset(
    {
        "troque-por-uma-chave-aleatoria-de-32-bytes",
        "changeme",
        "secret",
        "docs-only-secret",
    }
)


class ConfiguracaoInicial(BaseSettings):
    """Configurações lidas antes do ciclo de vida da aplicação.

    Usada apenas para montar middlewares que precisam de valores no momento em
    que a aplicação é criada, sem exigir que todas as variáveis obrigatórias
    já estejam presentes durante importações de ferramentas e documentação.

    Attributes:
        cors_origins: Origens permitidas para CORS, separadas por vírgula.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    cors_origins: str = ""

    @property
    def lista_cors(self) -> tuple[str, ...]:
        """Retorna as origens CORS normalizadas e sem entradas vazias."""
        return tuple(
            origem.strip().rstrip("/")
            for origem in self.cors_origins.split(",")
            if origem.strip()
        )


class Settings(ConfiguracaoInicial):
    """Configurações da aplicação.

    Attributes:
        environment: Nome do ambiente de execução (padrão ``"development"``).
        log_level: Nível de logging da aplicação (padrão ``"INFO"``).
        database_url: URL SQLAlchemy assíncrona do PostgreSQL, usando o driver
            ``postgresql+psycopg://``.
        secret_key: Chave secreta usada para assinar tokens JWT.
        jwt_algorithm: Algoritmo HMAC permitido para JWT.
        access_token_expire_minutes: Validade do Access Token em minutos.
        refresh_token_expire_days: Validade do Refresh Token em dias.
        docs_enabled: Sobrescreve a exposição de ``/docs``, ``/redoc`` e
            ``/openapi.json``. Quando ``None``, fica desabilitada em produção.
        auth_rate_limit_enabled: Ativa o limite de tentativas em memória nas
            rotas públicas de autenticação.
        auth_rate_limit_attempts: Máximo de tentativas por IP e rota dentro da
            janela configurada.
        auth_rate_limit_window_seconds: Duração da janela de rate limit em
            segundos.
        cors_origins: Origens permitidas para CORS, separadas por vírgula.

    Raises:
        ValidationError: Quando alguma configuração obrigatória está ausente
            ou possui valor inválido.
    """

    environment: str = "development"
    log_level: str = "INFO"
    database_url: str = Field(..., min_length=1)
    secret_key: SecretStr = Field(...)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=30, gt=0)
    refresh_token_expire_days: int = Field(default=7, gt=0)
    docs_enabled: bool | None = None
    auth_rate_limit_enabled: bool = True
    auth_rate_limit_attempts: int = Field(default=10, gt=0)
    auth_rate_limit_window_seconds: int = Field(default=60, gt=0)

    @property
    def producao(self) -> bool:
        """Indica se a aplicação está configurada para produção."""
        return self.environment == "production"

    @property
    def documentacao_habilitada(self) -> bool:
        """Indica se a documentação interativa deve ficar exposta."""
        if self.docs_enabled is not None:
            return self.docs_enabled
        return not self.producao

    @field_validator("environment")
    @classmethod
    def normalizar_environment(cls, valor: str) -> str:
        """Normaliza o ambiente para minúsculas e sem espaços.

        Args:
            valor: Nome do ambiente informado em ``ENVIRONMENT``.

        Returns:
            str: Ambiente normalizado.

        Raises:
            ValueError: Quando o ambiente está vazio.
        """
        ambiente = valor.strip().lower()
        if not ambiente:
            raise ValueError("ENVIRONMENT não pode ficar vazio")
        return ambiente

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

    @field_validator("secret_key")
    @classmethod
    def validar_secret_key(cls, valor: SecretStr) -> SecretStr:
        """Valida o tamanho mínimo da chave secreta JWT.

        Args:
            valor: Chave secreta recebida em ``SECRET_KEY``.

        Returns:
            SecretStr: Chave secreta preservada como valor mascarado.

        Raises:
            ValueError: Quando a chave tem menos de 32 caracteres.
        """
        tamanho = len(valor.get_secret_value().strip())
        if tamanho < _TAMANHO_MINIMO_SECRET_KEY:
            raise ValueError(
                "SECRET_KEY deve ter pelo menos "
                f"{_TAMANHO_MINIMO_SECRET_KEY} caracteres"
            )
        return SecretStr(valor.get_secret_value().strip())

    @field_validator("jwt_algorithm")
    @classmethod
    def validar_jwt_algorithm(cls, valor: str) -> str:
        """Valida o algoritmo JWT contra a allowlist de algoritmos HMAC.

        Args:
            valor: Algoritmo informado em ``JWT_ALGORITHM``.

        Returns:
            str: Algoritmo normalizado em maiúsculas.

        Raises:
            ValueError: Quando o algoritmo não é permitido.
        """
        algoritmo = valor.strip().upper()
        if algoritmo not in _ALGORITMOS_JWT_PERMITIDOS:
            permitidos = ", ".join(sorted(_ALGORITMOS_JWT_PERMITIDOS))
            raise ValueError(
                f"JWT_ALGORITHM inválido: {valor}. Use um de: {permitidos}"
            )
        return algoritmo

    @model_validator(mode="after")
    def validar_segredo_de_producao(self) -> Self:
        """Rejeita chaves secretas de exemplo quando o ambiente é produção.

        Returns:
            Self: A própria instância, quando a combinação é válida.

        Raises:
            ValueError: Quando ``ENVIRONMENT=production`` e ``SECRET_KEY``
                ainda usa um valor placeholder conhecido.
        """
        if self.producao and self.secret_key.get_secret_value() in _SECRET_KEYS_EXEMPLO:
            raise ValueError(
                "SECRET_KEY de exemplo não pode ser usada em produção; "
                "gere uma chave aleatória com pelo menos 32 caracteres"
            )
        return self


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
