"""Repositório de persistência dos Refresh Tokens.

Os tokens são sempre identificados pelo hash SHA-256 hexadecimal; o valor em
texto puro nunca é persistido nem consultado neste repositório.
"""

from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import RefreshTokenModel


class RefreshTokenRepository:
    """Operações de persistência para a tabela ``refresh_tokens``.

    Args:
        sessao: Sessão assíncrona vinculada à transação da requisição.
    """

    def __init__(self, sessao: AsyncSession) -> None:
        """Inicializa o repositório com a sessão informada."""
        self._sessao = sessao

    async def criar(self, token: RefreshTokenModel) -> RefreshTokenModel:
        """Insere um novo registro de Refresh Token.

        Args:
            token: Modelo ORM contendo apenas o hash SHA-256 do token.

        Returns:
            RefreshTokenModel: O mesmo modelo após o ``flush``.
        """
        self._sessao.add(token)
        await self._sessao.flush()
        return token

    async def buscar_por_hash(
        self,
        token_hash: str,
        *,
        para_atualizacao: bool = False,
    ) -> RefreshTokenModel | None:
        """Busca um Refresh Token pelo hash SHA-256.

        Args:
            token_hash: Digest SHA-256 hexadecimal do token.
            para_atualizacao: Quando ``True``, aplica ``SELECT ... FOR
                UPDATE`` para serializar renovações concorrentes do mesmo
                token.

        Returns:
            RefreshTokenModel | None: Registro encontrado ou ``None`` quando
            não existe.
        """
        consulta = select(RefreshTokenModel).where(
            RefreshTokenModel.token_hash == token_hash
        )
        if para_atualizacao:
            consulta = consulta.with_for_update()

        resultado = await self._sessao.execute(consulta)
        return resultado.scalar_one_or_none()

    async def revogar(
        self,
        token: RefreshTokenModel,
        *,
        quando: datetime | None = None,
    ) -> RefreshTokenModel:
        """Marca um Refresh Token como revogado e persiste a alteração.

        Args:
            token: Registro a ser revogado.
            quando: Instante da revogação em UTC; usa o instante atual se
                omitido.

        Returns:
            RefreshTokenModel: O mesmo registro após o ``flush``.
        """
        if token.revogado_em is None:
            token.revogado_em = quando or datetime.now(UTC)
            await self._sessao.flush()
        return token

    async def revogar_todos_do_usuario(
        self,
        usuario_id: int,
        *,
        quando: datetime | None = None,
    ) -> int:
        """Revoga todos os Refresh Tokens ativos de um usuário.

        Args:
            usuario_id: Identificador do usuário proprietário dos tokens.
            quando: Instante da revogação em UTC; usa o instante atual se
                omitido.

        Returns:
            int: Quantidade de registros ativos efetivamente revogados.
        """
        instante = quando or datetime.now(UTC)
        comando = (
            update(RefreshTokenModel)
            .where(
                RefreshTokenModel.usuario_id == usuario_id,
                RefreshTokenModel.revogado_em.is_(None),
            )
            .values(revogado_em=instante)
        )
        resultado = await self._sessao.execute(comando)
        await self._sessao.flush()
        return int(resultado.rowcount or 0)
