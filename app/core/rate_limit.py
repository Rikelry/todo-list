"""Limite simples de tentativas em memória para autenticação.

O limitador usa janela deslizante por chave (IP e rota) e armazena os
instantes das tentativas em memória do processo. Não há dependência de Redis
ou de infraestrutura adicional; em múltiplos workers, o limite é aplicado por
processo, conforme documentado no guia de implantação.
"""

import asyncio
import math
import time
from collections import deque
from collections.abc import Callable
from functools import lru_cache

from fastapi import Request

from app.core.config import get_settings
from app.core.exceptions import MuitasTentativasError

_LIMITE_CHAVES_ANTES_DA_LIMPEZA = 1024


class LimitadorTentativas:
    """Janela deslizante de tentativas por chave.

    Args:
        max_tentativas: Número máximo de tentativas permitidas na janela.
        janela_segundos: Duração da janela em segundos.
        relogio: Função que retorna o instante atual em segundos; injetável em
            testes para evitar espera real.
    """

    def __init__(
        self,
        *,
        max_tentativas: int,
        janela_segundos: float,
        relogio: Callable[[], float] = time.monotonic,
    ) -> None:
        """Inicializa o limitador com a política informada."""
        self._max_tentativas = max_tentativas
        self._janela_segundos = janela_segundos
        self._relogio = relogio
        self._tentativas: dict[str, deque[float]] = {}
        self._lock = asyncio.Lock()

    async def verificar(self, chave: str) -> int | None:
        """Registra uma tentativa e informa se ela deve ser bloqueada.

        Args:
            chave: Identificador da origem e do endpoint.

        Returns:
            int | None: ``None`` quando a tentativa é permitida; caso contrário,
            os segundos restantes até a janela liberar nova tentativa.
        """
        async with self._lock:
            agora = self._relogio()
            fila = self._obter_fila(chave)
            self._descartar_expiradas(fila, agora)

            if len(fila) >= self._max_tentativas:
                espera = math.ceil(fila[0] + self._janela_segundos - agora)
                return max(1, espera)

            fila.append(agora)
            self._limpar_chaves_antigas(agora)
            return None

    def limpar(self) -> None:
        """Remove todas as tentativas registradas."""
        self._tentativas.clear()

    def _obter_fila(self, chave: str) -> deque[float]:
        """Retorna (ou cria) a fila de instantes da chave."""
        fila = self._tentativas.get(chave)
        if fila is None:
            fila = deque()
            self._tentativas[chave] = fila
        return fila

    def _descartar_expiradas(self, fila: deque[float], agora: float) -> None:
        """Remove da fila os instantes fora da janela atual."""
        limite = agora - self._janela_segundos
        while fila and fila[0] <= limite:
            fila.popleft()

    def _limpar_chaves_antigas(self, agora: float) -> None:
        """Descarta chaves sem tentativas válidas quando o mapa cresce."""
        if len(self._tentativas) <= _LIMITE_CHAVES_ANTES_DA_LIMPEZA:
            return

        for chave, fila in list(self._tentativas.items()):
            self._descartar_expiradas(fila, agora)
            if not fila:
                del self._tentativas[chave]


@lru_cache
def get_limitador(
    max_tentativas: int,
    janela_segundos: int,
) -> LimitadorTentativas:
    """Retorna o limitador compartilhado para a política informada.

    Args:
        max_tentativas: Número máximo de tentativas por chave na janela.
        janela_segundos: Duração da janela em segundos.

    Returns:
        LimitadorTentativas: Instância reutilizada entre requisições.

    Notes:
        O cache pode ser limpo em testes com ``get_limitador.cache_clear()``.
    """
    return LimitadorTentativas(
        max_tentativas=max_tentativas,
        janela_segundos=float(janela_segundos),
    )


async def limitar_tentativas_autenticacao(request: Request) -> None:
    """Dependência FastAPI que limita tentativas em rotas de autenticação.

    Args:
        request: Requisição atual, usada para identificar IP e rota.

    Raises:
        MuitasTentativasError: Quando o limite da janela foi atingido. Inclui
            o cabeçalho ``Retry-After`` com os segundos restantes.

    Notes:
        A chave combina o host do cliente e o caminho da rota. Quando a
        aplicação está atrás de um proxy reverso, o ``request.client.host``
        depende da configuração de encaminhamento confiável do servidor ASGI.
    """
    settings = get_settings()
    if not settings.auth_rate_limit_enabled:
        return

    host = request.client.host if request.client else "desconhecido"
    chave = f"{host}:{request.url.path}"
    espera = await get_limitador(
        settings.auth_rate_limit_attempts,
        settings.auth_rate_limit_window_seconds,
    ).verificar(chave)
    if espera is not None:
        raise MuitasTentativasError(headers={"Retry-After": str(espera)})
