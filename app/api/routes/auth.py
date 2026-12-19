"""Rotas REST de cadastro, login, renovação de tokens e logout."""

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import SessaoDb, UsuarioAtual
from app.core.rate_limit import limitar_tentativas_autenticacao
from app.schemas.auth import (
    LoginRequest,
    RenovarRequest,
    SairRequest,
    TokenResponse,
)
from app.schemas.usuario import Usuario, UsuarioCreate
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["autenticação"])

_RESPOSTA_401 = {401: {"description": "Credenciais ou token inválidos"}}
_RESPOSTA_409 = {409: {"description": "E-mail já cadastrado"}}
_RESPOSTA_429 = {429: {"description": "Muitas tentativas de autenticação"}}


@router.post(
    "/registrar",
    response_model=Usuario,
    status_code=status.HTTP_201_CREATED,
    summary="Cadastra um usuário",
    responses={**_RESPOSTA_409, **_RESPOSTA_429},
    dependencies=[Depends(limitar_tentativas_autenticacao)],
)
async def registrar_usuario(
    dados: UsuarioCreate,
    sessao: SessaoDb,
) -> Usuario:
    """Cadastra um novo usuário com e-mail único e senha protegida por Argon2.

    Args:
        dados: E-mail e senha validados pelo Pydantic.
        sessao: Sessão assíncrona exclusiva desta requisição.

    Returns:
        Usuario: Dados públicos do usuário criado, sem senha nem hash.

    Raises:
        UsuarioJaCadastradoError: Quando o e-mail já está cadastrado,
            convertido pelo handler global em resposta ``409``.
    """
    return await auth_service.registrar_usuario(sessao, dados)


@router.post(
    "/entrar",
    response_model=TokenResponse,
    summary="Autentica um usuário",
    responses={**_RESPOSTA_401, **_RESPOSTA_429},
    dependencies=[Depends(limitar_tentativas_autenticacao)],
)
async def entrar(dados: LoginRequest, sessao: SessaoDb) -> TokenResponse:
    """Autentica credenciais e emite Access Token e Refresh Token JWT.

    Args:
        dados: E-mail e senha informados.
        sessao: Sessão assíncrona exclusiva desta requisição.

    Returns:
        TokenResponse: Par de tokens e tipo ``bearer``.

    Raises:
        CredenciaisInvalidasError: Quando e-mail, senha ou situação do usuário
            não permitem o login, convertido pelo handler global em ``401``.
    """
    return await auth_service.autenticar_usuario(sessao, dados)


@router.post(
    "/renovar",
    response_model=TokenResponse,
    summary="Renova o par de tokens",
    responses={**_RESPOSTA_401, **_RESPOSTA_429},
    dependencies=[Depends(limitar_tentativas_autenticacao)],
)
async def renovar(dados: RenovarRequest, sessao: SessaoDb) -> TokenResponse:
    """Rotaciona o Refresh Token apresentado e emite um novo par de tokens.

    Args:
        dados: Refresh Token JWT atual em texto puro.
        sessao: Sessão assíncrona exclusiva desta requisição.

    Returns:
        TokenResponse: Novo par de Access e Refresh Tokens.

    Raises:
        RefreshTokenInvalidoError: Quando o token é inválido, expirado,
            revogado ou reutilizado, convertido em resposta ``401``.
    """
    return await auth_service.renovar_tokens(
        sessao,
        dados.refresh_token.get_secret_value(),
    )


@router.post(
    "/sair",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Encerra a sessão com revogação do Refresh Token",
    responses=_RESPOSTA_401,
)
async def sair(
    dados: SairRequest,
    sessao: SessaoDb,
    usuario: UsuarioAtual,
) -> Response:
    """Revoga o Refresh Token apresentado pelo usuário autenticado.

    Args:
        dados: Refresh Token JWT a ser revogado.
        sessao: Sessão assíncrona exclusiva desta requisição.
        usuario: Usuário autenticado pelo Access Token Bearer.

    Returns:
        Response: Resposta vazia com status ``204``.

    Raises:
        RefreshTokenInvalidoError: Quando o token é inválido, expirado, não
            existe ou não pertence ao usuário autenticado, convertido em
            resposta ``401``.
    """
    await auth_service.encerrar_sessao(
        sessao,
        usuario.id,
        dados.refresh_token.get_secret_value(),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
