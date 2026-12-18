"""Testes de integração dos fluxos HTTP de autenticação com PostgreSQL real."""

from datetime import UTC, datetime, timedelta

import pytest
from app.core.security import (
    criar_access_token,
    decodificar_token,
    gerar_hash_refresh_token,
    verificar_senha_sync,
)
from app.database.models import RefreshTokenModel, UsuarioModel
from sqlalchemy import func, select, update

pytestmark = pytest.mark.integration

_SENHA = "senha-segura-123"
_OUTRO_EMAIL = "outro.usuario@exemplo.com"


def _registrar(client, email: str, senha: str = _SENHA):
    return client.post(
        "/auth/registrar",
        json={"email": email, "senha": senha},
    )


def _entrar(client, email: str, senha: str = _SENHA):
    return client.post(
        "/auth/entrar",
        json={"email": email, "senha": senha},
    )


def test_registrar_retorna_201_com_usuario_publico_sem_tokens_nem_hash(
    client_anonimo,
):
    resposta = _registrar(client_anonimo, "Novo.Usuario@Exemplo.COM")

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert set(corpo) == {
        "id",
        "email",
        "ativo",
        "data_criacao",
        "data_atualizacao",
    }
    assert corpo["id"] == 1
    assert corpo["email"] == "novo.usuario@exemplo.com"
    assert corpo["ativo"] is True
    texto = resposta.text
    for proibido in ("senha", "senha_hash", "access_token", "refresh_token", _SENHA):
        assert proibido not in texto


async def test_registrar_persiste_hash_argon2_nunca_senha_em_texto_puro(
    client_anonimo,
    sessao_teste,
):
    resposta = _registrar(client_anonimo, "Hash@Exemplo.com")

    assert resposta.status_code == 201
    usuario = (
        await sessao_teste.execute(
            select(UsuarioModel).where(UsuarioModel.email == "hash@exemplo.com")
        )
    ).scalar_one()
    assert usuario.senha_hash != _SENHA
    assert usuario.senha_hash.startswith("$argon2")
    assert _SENHA not in usuario.senha_hash
    assert verificar_senha_sync(_SENHA, usuario.senha_hash) is True


def test_registrar_rejeita_email_duplicado_sem_diferenciar_maiusculas(
    client_anonimo,
):
    assert _registrar(client_anonimo, "duplicado@exemplo.com").status_code == 201

    resposta = _registrar(client_anonimo, "DUPLICADO@EXEMPLO.COM")

    assert resposta.status_code == 409
    assert resposta.json() == {"detail": "E-mail já cadastrado"}


def test_entrar_emite_par_de_tokens_e_tipo_bearer(client_anonimo, sessao_teste):
    assert _registrar(client_anonimo, "login@exemplo.com").status_code == 201

    resposta = _entrar(client_anonimo, "LOGIN@Exemplo.com")

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert set(corpo) == {"access_token", "refresh_token", "token_type"}
    assert corpo["token_type"] == "bearer"
    assert corpo["access_token"] != corpo["refresh_token"]
    access = decodificar_token(corpo["access_token"], "access")
    refresh = decodificar_token(corpo["refresh_token"], "refresh")
    assert access.usuario_id == 1
    assert refresh.usuario_id == 1
    assert access.jti != refresh.jti


async def test_entrar_persiste_somente_hash_sha256_do_refresh_token(
    client_anonimo,
    sessao_teste,
):
    assert _registrar(client_anonimo, "token@exemplo.com").status_code == 201
    token_refresh = _entrar(client_anonimo, "token@exemplo.com").json()["refresh_token"]

    registro = (await sessao_teste.execute(select(RefreshTokenModel))).scalar_one()

    assert registro.usuario_id == 1
    assert registro.token_hash == gerar_hash_refresh_token(token_refresh)
    assert len(registro.token_hash) == 64
    assert registro.token_hash != token_refresh
    assert token_refresh not in registro.token_hash
    assert registro.revogado_em is None
    assert registro.data_expiracao > datetime.now(UTC)


@pytest.mark.parametrize(
    ("email", "senha"),
    [
        ("nao.existe@exemplo.com", _SENHA),
        ("login@exemplo.com", "senha-incorreta-123"),
    ],
)
def test_entrar_com_credenciais_invalidas_responde_401_generico(
    client_anonimo,
    email,
    senha,
):
    assert _registrar(client_anonimo, "login@exemplo.com").status_code == 201

    resposta = _entrar(client_anonimo, email, senha)

    assert resposta.status_code == 401
    assert resposta.json() == {"detail": "Credenciais inválidas"}
    assert resposta.headers["www-authenticate"] == "Bearer"
    assert senha not in resposta.text


async def test_entrar_rejeita_usuario_inativo_com_mensagem_generica(
    client_anonimo,
    sessao_teste,
):
    assert _registrar(client_anonimo, "inativo@exemplo.com").status_code == 201
    async with sessao_teste.begin():
        await sessao_teste.execute(
            update(UsuarioModel)
            .where(UsuarioModel.email == "inativo@exemplo.com")
            .values(ativo=False)
        )

    resposta = _entrar(client_anonimo, "inativo@exemplo.com")

    assert resposta.status_code == 401
    assert resposta.json() == {"detail": "Credenciais inválidas"}
    assert resposta.headers["www-authenticate"] == "Bearer"


async def test_renovar_rotaciona_tokens_e_rejeita_reutilizacao_revogando_todos(
    client_anonimo,
    sessao_teste,
):
    assert _registrar(client_anonimo, "renovar@exemplo.com").status_code == 201
    login = _entrar(client_anonimo, "renovar@exemplo.com").json()

    renovada = client_anonimo.post(
        "/auth/renovar",
        json={"refresh_token": login["refresh_token"]},
    )

    assert renovada.status_code == 200
    corpo = renovada.json()
    assert corpo["token_type"] == "bearer"
    assert corpo["access_token"] != login["access_token"]
    assert corpo["refresh_token"] != login["refresh_token"]

    reutilizada = client_anonimo.post(
        "/auth/renovar",
        json={"refresh_token": login["refresh_token"]},
    )

    assert reutilizada.status_code == 401
    assert reutilizada.json() == {"detail": "Refresh Token inválido ou expirado"}
    assert reutilizada.headers["www-authenticate"] == "Bearer"

    total_ativos = (
        await sessao_teste.execute(
            select(func.count())
            .select_from(RefreshTokenModel)
            .where(RefreshTokenModel.revogado_em.is_(None))
        )
    ).scalar_one()
    assert total_ativos == 0

    novo_token_rejeitado = client_anonimo.post(
        "/auth/renovar",
        json={"refresh_token": corpo["refresh_token"]},
    )
    assert novo_token_rejeitado.status_code == 401


@pytest.mark.parametrize(
    "corpo",
    [
        {"refresh_token": "token-invalido"},
        {"refresh_token": "x" * 400},
    ],
)
def test_renovar_rejeita_token_invalido_sem_ecoar_valor(client_anonimo, corpo):
    resposta = client_anonimo.post("/auth/renovar", json=corpo)

    assert resposta.status_code == 401
    assert resposta.json() == {"detail": "Refresh Token inválido ou expirado"}
    assert resposta.headers["www-authenticate"] == "Bearer"
    assert corpo["refresh_token"] not in resposta.text


def test_renovar_com_refresh_token_vazio_responde_422_sem_echo(client_anonimo):
    resposta = client_anonimo.post("/auth/renovar", json={"refresh_token": ""})

    assert resposta.status_code == 422
    assert resposta.json()["detail"][0]["loc"] == ["body", "refresh_token"]
    assert "input" not in resposta.json()["detail"][0]


def test_renovar_com_refresh_token_longo_demais_responde_422(client_anonimo):
    token = "x" * 4097
    resposta = client_anonimo.post("/auth/renovar", json={"refresh_token": token})

    assert resposta.status_code == 422
    assert token not in resposta.text


def test_renovar_rejeita_access_token_no_campo_refresh(client_anonimo):
    assert _registrar(client_anonimo, "tipo@exemplo.com").status_code == 201
    login = _entrar(client_anonimo, "tipo@exemplo.com").json()

    resposta = client_anonimo.post(
        "/auth/renovar",
        json={"refresh_token": login["access_token"]},
    )

    assert resposta.status_code == 401
    assert resposta.headers["www-authenticate"] == "Bearer"


async def test_sair_revoga_refresh_mas_preserva_access_ate_expirar(
    client_anonimo,
    sessao_teste,
):
    assert _registrar(client_anonimo, "sair@exemplo.com").status_code == 201
    login = _entrar(client_anonimo, "sair@exemplo.com").json()
    cabecalho = {"Authorization": f"Bearer {login['access_token']}"}

    sem_bearer = client_anonimo.post(
        "/auth/sair",
        json={"refresh_token": login["refresh_token"]},
    )
    assert sem_bearer.status_code == 401
    assert sem_bearer.headers["www-authenticate"] == "Bearer"

    resposta = client_anonimo.post(
        "/auth/sair",
        headers=cabecalho,
        json={"refresh_token": login["refresh_token"]},
    )

    assert resposta.status_code == 204
    assert resposta.content == b""
    assert client_anonimo.get("/tarefas", headers=cabecalho).status_code == 200

    renovacao = client_anonimo.post(
        "/auth/renovar",
        json={"refresh_token": login["refresh_token"]},
    )
    assert renovacao.status_code == 401

    registro = (await sessao_teste.execute(select(RefreshTokenModel))).scalar_one()
    assert registro.revogado_em is not None


async def test_sair_rejeita_refresh_de_outro_usuario_sem_revogar(
    client_anonimo,
    sessao_teste,
):
    assert _registrar(client_anonimo, "dono@exemplo.com").status_code == 201
    assert _registrar(client_anonimo, _OUTRO_EMAIL).status_code == 201
    login_dono = _entrar(client_anonimo, "dono@exemplo.com").json()
    login_outro = _entrar(client_anonimo, _OUTRO_EMAIL).json()

    resposta = client_anonimo.post(
        "/auth/sair",
        headers={"Authorization": f"Bearer {login_dono['access_token']}"},
        json={"refresh_token": login_outro["refresh_token"]},
    )

    assert resposta.status_code == 401
    assert resposta.headers["www-authenticate"] == "Bearer"
    ativos = (
        await sessao_teste.execute(
            select(func.count())
            .select_from(RefreshTokenModel)
            .where(RefreshTokenModel.usuario_id == 2)
            .where(RefreshTokenModel.revogado_em.is_(None))
        )
    ).scalar_one()
    assert ativos == 1


def test_access_expirado_e_refresh_como_bearer_retornam_401_com_wwa(
    client_anonimo,
):
    assert _registrar(client_anonimo, "bearer@exemplo.com").status_code == 201
    login = _entrar(client_anonimo, "bearer@exemplo.com").json()
    expirado = criar_access_token(
        usuario_id=1,
        agora=datetime.now(UTC) - timedelta(days=2),
    )

    for token in (expirado, login["refresh_token"], "token-malformado"):
        resposta = client_anonimo.get(
            "/tarefas",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resposta.status_code == 401
        assert resposta.headers["www-authenticate"] == "Bearer"
        assert resposta.json() == {"detail": "Token inválido ou expirado"}
        assert token not in resposta.text


async def test_access_de_usuario_inativo_e_rejeitado(client_anonimo, sessao_teste):
    assert _registrar(client_anonimo, "bloqueado@exemplo.com").status_code == 201
    login = _entrar(client_anonimo, "bloqueado@exemplo.com").json()
    async with sessao_teste.begin():
        await sessao_teste.execute(
            update(UsuarioModel).where(UsuarioModel.id == 1).values(ativo=False)
        )

    resposta = client_anonimo.get(
        "/tarefas",
        headers={"Authorization": f"Bearer {login['access_token']}"},
    )

    assert resposta.status_code == 401
    assert resposta.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    ("metodo", "caminho", "corpo"),
    [
        ("GET", "/tarefas", None),
        ("POST", "/tarefas", {"titulo": "Sem dono"}),
        ("GET", "/tarefas/1", None),
        ("DELETE", "/tarefas/1", None),
    ],
)
def test_rotas_de_tarefas_exigem_autenticacao(
    client_anonimo,
    metodo,
    caminho,
    corpo,
):
    resposta = client_anonimo.request(metodo, caminho, json=corpo)

    assert resposta.status_code == 401
    assert resposta.headers["www-authenticate"] == "Bearer"
    assert resposta.json() == {"detail": "Autenticação necessária"}


def test_rotas_publicas_funcionam_sem_autenticacao(client_anonimo):
    assert client_anonimo.get("/").status_code == 200
    assert client_anonimo.get("/health").json() == {"status": "ok"}


def test_nao_existe_endpoint_auth_me(client):
    assert client.get("/auth/me").status_code == 404


def test_entrar_com_senha_curta_responde_422_sem_echo(client_anonimo):
    resposta = client_anonimo.post(
        "/auth/entrar",
        json={"email": "curta@exemplo.com", "senha": "1234567"},
    )

    assert resposta.status_code == 422
    detalhe = resposta.json()["detail"]
    assert detalhe
    assert any(erro["loc"] == ["body", "senha"] for erro in detalhe)
    assert "input" not in detalhe[0]
    assert "1234567" not in resposta.text


@pytest.mark.parametrize(
    "rota",
    ["/auth/registrar", "/auth/entrar", "/auth/renovar"],
)
def test_corpo_de_autenticacao_invalido_nao_ecoa_valor(client_anonimo, rota):
    segredo = "segredo-super-secreto"
    resposta = client_anonimo.post(
        rota,
        content=f'"{segredo}"',
        headers={"content-type": "application/json"},
    )

    assert resposta.status_code == 422
    assert segredo not in resposta.text
    assert "input" not in resposta.text


def test_sair_com_corpo_invalido_nao_ecoa_valor(client):
    segredo = "segredo-super-secreto"
    resposta = client.post(
        "/auth/sair",
        content=f'"{segredo}"',
        headers={"content-type": "application/json"},
    )

    assert resposta.status_code == 422
    assert segredo not in resposta.text
    assert "input" not in resposta.text
