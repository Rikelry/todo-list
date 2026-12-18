"""Repositório de persistência dos usuários.

Concentra apenas consultas e operações de banco de dados. Normalização de
e-mail, verificação de duplicidade e mensagens de negócio pertencem aos
services.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import UsuarioModel


class UsuarioRepository:
    """Operações de persistência para a tabela ``usuarios``.

    Args:
        sessao: Sessão assíncrona vinculada à transação da requisição.
    """

    def __init__(self, sessao: AsyncSession) -> None:
        """Inicializa o repositório com a sessão informada."""
        self._sessao = sessao

    async def criar(self, usuario: UsuarioModel) -> UsuarioModel:
        """Insere um novo usuário no banco e obtém o identificador gerado.

        Args:
            usuario: Modelo ORM a ser persistido.

        Returns:
            UsuarioModel: O mesmo modelo, com dados gerados pelo banco já
            carregados após o ``flush``.
        """
        self._sessao.add(usuario)
        await self._sessao.flush()
        return usuario

    async def buscar_por_id(self, usuario_id: int) -> UsuarioModel | None:
        """Busca um usuário pelo identificador.

        Args:
            usuario_id: Identificador único do usuário.

        Returns:
            UsuarioModel | None: Modelo encontrado ou ``None`` quando não
            existe.
        """
        consulta = select(UsuarioModel).where(UsuarioModel.id == usuario_id)
        return (await self._sessao.execute(consulta)).scalar_one_or_none()

    async def buscar_por_email(self, email: str) -> UsuarioModel | None:
        """Busca um usuário pelo e-mail já normalizado em minúsculas.

        Args:
            email: E-mail normalizado do usuário.

        Returns:
            UsuarioModel | None: Modelo encontrado ou ``None`` quando não
            existe.
        """
        consulta = select(UsuarioModel).where(UsuarioModel.email == email)
        return (await self._sessao.execute(consulta)).scalar_one_or_none()
