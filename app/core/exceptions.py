"""Exceções de domínio da aplicação.

As exceções definidas neste módulo representam erros de negócio
independentes do transporte HTTP. A tradução para códigos de status e
respostas JSON é responsabilidade dos handlers registrados em
:mod:`app.core.handlers`.
"""

from typing import ClassVar

_WWW_AUTHENTICATE_BEARER = {"WWW-Authenticate": "Bearer"}


class AppError(Exception):
    """Erro base de domínio da aplicação.

    Subclasses definem ``status_code``, ``detail`` e, opcionalmente,
    ``headers`` padrões, que podem ser sobrescritos na instanciação para casos
    específicos.

    Args:
        detail: Mensagem pública do erro. Quando ``None``, mantém o texto
            padrão definido na classe.
        status_code: Código HTTP associado ao erro. Quando ``None``, mantém o
            código padrão definido na classe.
        headers: Cabeçalhos HTTP adicionais enviados na resposta de erro.

    Attributes:
        status_code: Código HTTP que o handler usará na resposta.
        detail: Mensagem exibida ao cliente no campo ``detail`` do JSON.
        headers: Cabeçalhos adicionais da resposta, quando houver.

    Examples:
        >>> erro = AppError("Falha ao processar", status_code=422)
        >>> erro.status_code
        422
        >>> erro.detail
        'Falha ao processar'
    """

    status_code: int = 500
    detail: str = "Erro interno do servidor"
    headers: ClassVar[dict[str, str] | None] = None

    def __init__(
        self,
        detail: str | None = None,
        *,
        status_code: int | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        """Inicializa a exceção com detalhe, status e headers opcionais."""
        if detail is not None:
            self.detail = detail
        if status_code is not None:
            self.status_code = status_code
        if headers is not None:
            self.headers = headers
        super().__init__(self.detail)


class NaoEncontradoError(AppError):
    """Erro de domínio para recurso inexistente (HTTP 404).

    Serve como base para exceções específicas de recursos não encontrados,
    como :class:`TarefaNaoEncontradaError`.
    """

    status_code = 404
    detail = "Recurso não encontrado"


class TarefaNaoEncontradaError(NaoEncontradoError):
    """Indica que a tarefa solicitada não existe ou não pertence ao usuário.

    Notes:
        A mensagem ``"Tarefa não encontrada"`` faz parte do contrato HTTP
        atual da API e é verificada pelos testes de integração.
    """

    detail = "Tarefa não encontrada"


class NaoAutenticadoError(AppError):
    """Indica ausência de credenciais Bearer válidas na requisição."""

    status_code = 401
    detail = "Autenticação necessária"
    headers = _WWW_AUTHENTICATE_BEARER


class TokenInvalidoError(AppError):
    """Indica token JWT de acesso ausente, inválido, expirado ou de tipo errado."""

    status_code = 401
    detail = "Token inválido ou expirado"
    headers = _WWW_AUTHENTICATE_BEARER


class CredenciaisInvalidasError(AppError):
    """Indica combinação inválida de e-mail e senha no login."""

    status_code = 401
    detail = "Credenciais inválidas"
    headers = _WWW_AUTHENTICATE_BEARER


class RefreshTokenInvalidoError(AppError):
    """Indica Refresh Token inexistente, expirado, revogado ou reutilizado."""

    status_code = 401
    detail = "Refresh Token inválido ou expirado"
    headers = _WWW_AUTHENTICATE_BEARER


class UsuarioJaCadastradoError(AppError):
    """Indica tentativa de cadastro com e-mail já existente."""

    status_code = 409
    detail = "E-mail já cadastrado"


class MuitasTentativasError(AppError):
    """Indica excesso de tentativas em endpoints de autenticação.

    Notes:
        O cabeçalho ``Retry-After`` é informado na instanciação com os
        segundos restantes até a janela permitir novas tentativas.
    """

    status_code = 429
    detail = "Muitas tentativas; tente novamente mais tarde"
