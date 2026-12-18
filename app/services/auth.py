"""Regras de negócio de autenticação, tokens e sessões.

Os services delimitam transações na ``AsyncSession`` da requisição, executam
hash e verificação Argon2 em threadpool e persistem Refresh Tokens somente
como hash SHA-256.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import (
    CredenciaisInvalidasError,
    RefreshTokenInvalidoError,
    TokenInvalidoError,
    UsuarioJaCadastradoError,
)
from app.core.security import (
    criar_access_token,
    criar_refresh_token,
    decodificar_token,
    gerar_hash_refresh_token,
    gerar_hash_senha,
    verificar_senha,
)
from app.database.models import RefreshTokenModel, UsuarioModel
from app.repositories.refresh_token import RefreshTokenRepository
from app.repositories.usuario import UsuarioRepository
from app.schemas.auth import LoginRequest, TokenResponse
from app.schemas.usuario import Usuario, UsuarioCreate

# Hash Argon2id válido de uma senha descartável. É verificado quando o e-mail
# informado no login não existe, para que o custo de Argon2 seja equivalente ao
# de uma senha incorreta e não revele a existência do usuário por tempo.
_HASH_SENHA_DUMMY = (
    "$argon2id$v=19$m=65536,t=3,p=4$"
    "cUL5V1KnWbJX+nv4tPz9pg$SXyxrpdOOWG1x7aSlkVpfsMHaowYLFJN2JyyN3BcJjA"
)


def _normalizar_email(email: str) -> str:
    """Remove espaços das extremidades e converte o e-mail para minúsculas."""
    return email.strip().lower()


def _decodificar_refresh_token(refresh_token: str) -> int:
    """Valida o Refresh Token e retorna o identificador do usuário.

    Args:
        refresh_token: Refresh Token JWT em texto puro.

    Returns:
        int: Identificador do usuário extraído da claim ``sub``.

    Raises:
        RefreshTokenInvalidoError: Quando o token é inválido, expirado ou não
            é do tipo ``refresh``.
    """
    try:
        dados = decodificar_token(refresh_token, "refresh")
    except TokenInvalidoError:
        raise RefreshTokenInvalidoError() from None
    return dados.usuario_id


def _emitir_par_tokens(
    usuario_id: int,
    agora: datetime,
) -> tuple[TokenResponse, RefreshTokenModel]:
    """Cria Access e Refresh Tokens e o registro ORM do hash SHA-256.

    Args:
        usuario_id: Identificador do usuário autenticado.
        agora: Instante UTC usado como base das validades.

    Returns:
        tuple[TokenResponse, RefreshTokenModel]: Resposta com os tokens em
        texto puro e registro contendo somente o hash do Refresh Token.
    """
    settings = get_settings()
    access_token = criar_access_token(usuario_id, agora=agora)
    refresh_token = criar_refresh_token(usuario_id, agora=agora)
    validade = timedelta(days=settings.refresh_token_expire_days)
    data_expiracao = (agora + validade).replace(microsecond=0)
    registro = RefreshTokenModel(
        usuario_id=usuario_id,
        token_hash=gerar_hash_refresh_token(refresh_token),
        data_expiracao=data_expiracao,
        data_criacao=agora,
    )
    resposta = TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",  # noqa: S106
    )
    return resposta, registro


async def registrar_usuario(
    sessao: AsyncSession,
    dados: UsuarioCreate,
) -> Usuario:
    """Cadastra um novo usuário com senha protegida por Argon2.

    Args:
        sessao: Sessão assíncrona da requisição.
        dados: E-mail e senha validados pelo schema de entrada.

    Returns:
        Usuario: Dados públicos do usuário criado, sem senha nem hash.

    Raises:
        UsuarioJaCadastradoError: Quando já existe usuário com o mesmo e-mail,
            inclusive em caso de corrida detectada pela constraint única.
    """
    email = _normalizar_email(str(dados.email))
    senha_hash = await gerar_hash_senha(dados.senha.get_secret_value())
    agora = datetime.now(UTC)
    modelo = UsuarioModel(
        email=email,
        senha_hash=senha_hash,
        ativo=True,
        data_criacao=agora,
        data_atualizacao=agora,
    )
    repositorio = UsuarioRepository(sessao)
    try:
        async with sessao.begin():
            existente = await repositorio.buscar_por_email(email)
            if existente is not None:
                raise UsuarioJaCadastradoError()
            modelo = await repositorio.criar(modelo)
    except IntegrityError:
        raise UsuarioJaCadastradoError() from None
    return Usuario.model_validate(modelo)


async def autenticar_usuario(
    sessao: AsyncSession,
    dados: LoginRequest,
) -> TokenResponse:
    """Autentica um usuário e emite um par de Access e Refresh Tokens.

    Args:
        sessao: Sessão assíncrona da requisição.
        dados: E-mail e senha informados no login.

    Returns:
        TokenResponse: Access Token e Refresh Token recém-emitidos. O Refresh
        Token é persistido apenas como hash SHA-256.

    Raises:
        CredenciaisInvalidasError: Quando o e-mail não existe, a senha está
            incorreta ou o usuário está inativo. A mensagem é genérica para
            não revelar qual verificação falhou.
    """
    email = _normalizar_email(str(dados.email))
    repositorio_usuarios = UsuarioRepository(sessao)

    async with sessao.begin():
        usuario = await repositorio_usuarios.buscar_por_email(email)

    senha = dados.senha.get_secret_value()
    senha_hash = usuario.senha_hash if usuario is not None else _HASH_SENHA_DUMMY
    senha_valida = await verificar_senha(senha, senha_hash)
    if usuario is None or not usuario.ativo or not senha_valida:
        raise CredenciaisInvalidasError()

    agora = datetime.now(UTC)
    resposta, registro = _emitir_par_tokens(usuario.id, agora)
    async with sessao.begin():
        await RefreshTokenRepository(sessao).criar(registro)
    return resposta


async def renovar_tokens(
    sessao: AsyncSession,
    refresh_token: str,
) -> TokenResponse:
    """Rotaciona um Refresh Token válido e emite um novo par de tokens.

    A busca usa ``SELECT ... FOR UPDATE`` dentro de uma única transação para
    serializar renovações simultâneas do mesmo token. Se o token já estiver
    revogado, todos os Refresh Tokens ativos do usuário são revogados e a
    revogação é confirmada em ``commit`` antes de o erro ``401`` ser
    propagado.

    Args:
        sessao: Sessão assíncrona da requisição.
        refresh_token: Refresh Token JWT em texto puro apresentado pelo
            cliente.

    Returns:
        TokenResponse: Novo par de Access e Refresh Tokens.

    Raises:
        RefreshTokenInvalidoError: Quando o token é inválido, expirado, não
            existe no banco, foi revogado/reutilizado, pertence a outro
            usuário ou o usuário está inativo.
    """
    usuario_id_token = _decodificar_refresh_token(refresh_token)
    token_hash = gerar_hash_refresh_token(refresh_token)
    agora = datetime.now(UTC)
    repositorio = RefreshTokenRepository(sessao)
    resposta: TokenResponse | None = None
    reutilizado = False

    async with sessao.begin():
        registro = await repositorio.buscar_por_hash(
            token_hash,
            para_atualizacao=True,
        )
        if registro is None or registro.usuario_id != usuario_id_token:
            raise RefreshTokenInvalidoError()

        if registro.revogado_em is not None:
            await repositorio.revogar_todos_do_usuario(
                registro.usuario_id,
                quando=agora,
            )
            reutilizado = True
        else:
            if registro.data_expiracao <= agora:
                raise RefreshTokenInvalidoError()

            usuario = await UsuarioRepository(sessao).buscar_por_id(registro.usuario_id)
            if usuario is None or not usuario.ativo:
                raise RefreshTokenInvalidoError()

            await repositorio.revogar(registro, quando=agora)
            resposta, novo_registro = _emitir_par_tokens(registro.usuario_id, agora)
            await repositorio.criar(novo_registro)

    if reutilizado:
        raise RefreshTokenInvalidoError()
    if resposta is None:  # pragma: no cover - salvaguarda estrutural
        raise RefreshTokenInvalidoError()
    return resposta


async def encerrar_sessao(
    sessao: AsyncSession,
    usuario_id: int,
    refresh_token: str,
) -> None:
    """Revoga o Refresh Token apresentado no logout do usuário atual.

    Args:
        sessao: Sessão assíncrona da requisição.
        usuario_id: Identificador do usuário autenticado pelo Access Token.
        refresh_token: Refresh Token JWT a ser revogado.

    Raises:
        RefreshTokenInvalidoError: Quando o token é inválido, expirado, não
            existe no banco ou não pertence ao usuário autenticado.

    Notes:
        O Access Token não é invalidado imediatamente; permanece válido até a
        expiração curta configurada.
    """
    usuario_id_token = _decodificar_refresh_token(refresh_token)
    if usuario_id_token != usuario_id:
        raise RefreshTokenInvalidoError()

    token_hash = gerar_hash_refresh_token(refresh_token)
    agora = datetime.now(UTC)
    repositorio = RefreshTokenRepository(sessao)

    async with sessao.begin():
        registro = await repositorio.buscar_por_hash(
            token_hash,
            para_atualizacao=True,
        )
        if registro is None or registro.usuario_id != usuario_id:
            raise RefreshTokenInvalidoError()
        await repositorio.revogar(registro, quando=agora)
