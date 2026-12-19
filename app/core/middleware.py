"""Middlewares ASGI transversais da aplicação."""

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import get_settings

_CAMINHOS_DOCUMENTACAO = frozenset({"/docs", "/redoc", "/openapi.json"})

_CABECALHOS_SEGURANCA = (
    ("x-content-type-options", "nosniff"),
    ("x-frame-options", "DENY"),
    ("referrer-policy", "no-referrer"),
    ("permissions-policy", "geolocation=(), microphone=(), camera=()"),
)


class CabecalhosSegurancaMiddleware:
    """Adiciona cabeçalhos de segurança e impede cache de autenticação.

    Notes:
        ``Strict-Transport-Security`` só é enviado quando
        ``ENVIRONMENT=production``. Respostas de qualquer rota sob ``/auth/``
        recebem ``Cache-Control: no-store`` e ``Pragma: no-cache``.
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
        """Acrescenta cabeçalhos ao início das respostas HTTP."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        cabecalhos = list(_CABECALHOS_SEGURANCA)
        if get_settings().producao:
            cabecalhos.append(
                (
                    "strict-transport-security",
                    "max-age=31536000; includeSubDomains",
                )
            )
        if scope.get("path", "").startswith("/auth/"):
            cabecalhos.extend(
                (
                    ("cache-control", "no-store"),
                    ("pragma", "no-cache"),
                )
            )

        async def enviar_com_cabecalhos(message: Message) -> None:
            if message["type"] == "http.response.start":
                cabecalhos_resposta = MutableHeaders(scope=message)
                for nome, valor in cabecalhos:
                    cabecalhos_resposta[nome] = valor
            await send(message)

        await self.app(scope, receive, enviar_com_cabecalhos)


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
