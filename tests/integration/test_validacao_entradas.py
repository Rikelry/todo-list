"""Testes de integração dos limites de entrada das tarefas."""

import pytest

pytestmark = pytest.mark.integration


def test_criar_normaliza_espacos_em_titulo_e_tags(client):
    resposta = client.post(
        "/tarefas",
        json={"titulo": "  Estudar  ", "tags": ["  python  "]},
    )

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["titulo"] == "Estudar"
    assert corpo["tags"] == ["python"]


def test_criar_rejeita_titulo_so_com_espacos(client):
    resposta = client.post("/tarefas", json={"titulo": "   "})

    assert resposta.status_code == 422


def test_criar_rejeita_caractere_nulo(client):
    resposta = client.post("/tarefas", json={"titulo": "Tarefa\x00inválida"})

    assert resposta.status_code == 422


def test_criar_rejeita_tags_acima_do_limite(client):
    resposta = client.post(
        "/tarefas",
        json={"titulo": "Tarefa", "tags": ["tag"] * 21},
    )

    assert resposta.status_code == 422


def test_criar_rejeita_tag_vazia_ou_longa(client):
    for tags in ([""], ["a" * 51]):
        resposta = client.post(
            "/tarefas",
            json={"titulo": "Tarefa", "tags": tags},
        )

        assert resposta.status_code == 422


def test_patch_rejeita_titulo_so_com_espacos(client):
    criada = client.post("/tarefas", json={"titulo": "Tarefa"}).json()

    resposta = client.patch(f"/tarefas/{criada['id']}", json={"titulo": "   "})

    assert resposta.status_code == 422


def test_patch_rejeita_tags_acima_do_limite(client):
    criada = client.post("/tarefas", json={"titulo": "Tarefa"}).json()

    resposta = client.patch(
        f"/tarefas/{criada['id']}",
        json={"tags": ["tag"] * 21},
    )

    assert resposta.status_code == 422
