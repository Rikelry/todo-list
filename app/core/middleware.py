"""Middlewares ASGI transversais da aplicação."""

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import get_settings

_CAMINHOS_DOCUMENTACAO = frozenset({"/docs", "/redoc", "/openapi.json"})


class ControleDocumentacaoMiddleware:
    """Bloqueia a documentação interativa quando desabilitada.

    Notes:
        Em produção, ``/docs``, ``/redoc`` e ``/openapi.json`` respondem
        ``404`` por padrão. A configuração ``DOCS_ENABLED`` sobrescreve esse
        comportamento explicitamente.
    """

    def __init__(self, app: ASGIApp) -> None:
        """Guarda a aplicação ASGI encapsulada."""
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        """Intercepta requisições HTTP para as rotas de documentação."""
        if (
            scope["type"] == "http"
            and self._rota_de_documentacao(scope.get("path", ""))
            and not get_settings().documentacao_habilitada
        ):
            resposta = JSONResponse({"detail": "Not Found"}, status_code=404)
            await resposta(scope, receive, send)
            return

        await self.app(scope, receive, send)

    @staticmethod
    def _rota_de_documentacao(caminho: str) -> bool:
        """Indica se o caminho pertence às rotas de documentação."""
        return caminho in _CAMINHOS_DOCUMENTACAO or caminho.startswith("/docs/")
