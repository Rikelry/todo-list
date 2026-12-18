"""Exceções de domínio da aplicação.

As exceções definidas neste módulo representam erros de negócio
independentes do transporte HTTP. A tradução para códigos de status e
respostas JSON é responsabilidade dos handlers registrados em
:mod:`app.core.handlers`.
"""


class AppError(Exception):
    """Erro base de domínio da aplicação.

    Subclasses definem ``status_code`` e ``detail`` padrões, que podem ser
    sobrescritos na instanciação para casos específicos.

    Args:
        detail: Mensagem pública do erro. Quando ``None``, mantém o texto
            padrão definido na classe.
        status_code: Código HTTP associado ao erro. Quando ``None``, mantém o
            código padrão definido na classe.

    Attributes:
        status_code: Código HTTP que o handler usará na resposta.
        detail: Mensagem exibida ao cliente no campo ``detail`` do JSON.

    Examples:
        >>> erro = AppError("Falha ao processar", status_code=422)
        >>> erro.status_code
        422
        >>> erro.detail
        'Falha ao processar'
    """

    status_code: int = 500
    detail: str = "Erro interno do servidor"

    def __init__(
        self,
        detail: str | None = None,
        *,
        status_code: int | None = None,
    ) -> None:
        """Inicializa a exceção com detalhe e status opcionais."""
        if detail is not None:
            self.detail = detail
        if status_code is not None:
            self.status_code = status_code
        super().__init__(self.detail)


class NaoEncontradoError(AppError):
    """Erro de domínio para recurso inexistente (HTTP 404).

    Serve como base para exceções específicas de recursos não encontrados,
    como :class:`TarefaNaoEncontradaError`.
    """

    status_code = 404
    detail = "Recurso não encontrado"


class TarefaNaoEncontradaError(NaoEncontradoError):
    """Indica que a tarefa solicitada não existe no armazenamento.

    Notes:
        A mensagem ``"Tarefa não encontrada"`` faz parte do contrato HTTP
        atual da API e é verificada pelos testes de integração.
    """

    detail = "Tarefa não encontrada"
