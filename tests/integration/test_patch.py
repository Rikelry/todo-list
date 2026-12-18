"""Testes de integração do endpoint PATCH /tarefas/{tarefa_id}."""

import pytest

pytestmark = pytest.mark.integration


def test_patch_atualiza_apenas_titulo(client):
    criacao = client.post(
        "/tarefas",
        json={"titulo": "Original", "descricao": "Descrição", "tags": ["python"]},
    )
    tarefa_id = criacao.json()["id"]

    resposta = client.patch(f"/tarefas/{tarefa_id}", json={"titulo": "Novo título"})

    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["titulo"] == "Novo título"
    assert dados["descricao"] == "Descrição"
    assert dados["concluida"] is False
    assert dados["tags"] == ["python"]


def test_patch_marca_tarefa_como_concluida(client):
    criacao = client.post("/tarefas", json={"titulo": "Estudar Python"})
    tarefa_id = criacao.json()["id"]

    resposta = client.patch(f"/tarefas/{tarefa_id}", json={"concluida": True})

    assert resposta.status_code == 200
    assert resposta.json()["concluida"] is True
    assert resposta.json()["titulo"] == "Estudar Python"


def test_patch_substitui_e_limpa_tags(client):
    criacao = client.post("/tarefas", json={"titulo": "Estudar", "tags": ["python"]})
    tarefa_id = criacao.json()["id"]

    resposta = client.patch(f"/tarefas/{tarefa_id}", json={"tags": ["fastapi"]})
    assert resposta.status_code == 200
    assert resposta.json()["tags"] == ["fastapi"]

    resposta = client.patch(f"/tarefas/{tarefa_id}", json={"tags": []})
    assert resposta.status_code == 200
    assert resposta.json()["tags"] == []


def test_patch_preserva_data_criacao_e_atualiza_data_atualizacao(client):
    criacao = client.post("/tarefas", json={"titulo": "Estudar Python"})
    tarefa_id = criacao.json()["id"]
    data_criacao = criacao.json()["data_criacao"]
    data_atualizacao_anterior = criacao.json()["data_atualizacao"]

    resposta = client.patch(f"/tarefas/{tarefa_id}", json={"titulo": "Atualizado"})

    assert resposta.status_code == 200
    assert resposta.json()["data_criacao"] == data_criacao
    assert resposta.json()["data_atualizacao"] != data_atualizacao_anterior


def test_patch_tarefa_inexistente_retorna_404(client):
    resposta = client.patch("/tarefas/999", json={"titulo": "Inexistente"})

    assert resposta.status_code == 404
    assert resposta.json()["detail"] == "Tarefa não encontrada"


def test_patch_corpo_vazio_retorna_422(client):
    criacao = client.post("/tarefas", json={"titulo": "Estudar Python"})
    tarefa_id = criacao.json()["id"]

    resposta = client.patch(f"/tarefas/{tarefa_id}", json={})

    assert resposta.status_code == 422
    assert any(
        "Informe ao menos um campo" in erro["msg"] for erro in resposta.json()["detail"]
    )


def test_patch_campo_nulo_retorna_422(client):
    criacao = client.post("/tarefas", json={"titulo": "Estudar Python"})
    tarefa_id = criacao.json()["id"]

    resposta = client.patch(f"/tarefas/{tarefa_id}", json={"titulo": None})

    assert resposta.status_code == 422
    assert any(
        "não aceitam valor nulo" in erro["msg"] for erro in resposta.json()["detail"]
    )


def test_patch_tipo_invalido_retorna_422(client):
    criacao = client.post("/tarefas", json={"titulo": "Estudar Python"})
    tarefa_id = criacao.json()["id"]

    resposta = client.patch(f"/tarefas/{tarefa_id}", json={"titulo": 123})

    assert resposta.status_code == 422


def test_patch_campo_desconhecido_retorna_422(client):
    criacao = client.post("/tarefas", json={"titulo": "Estudar Python"})
    tarefa_id = criacao.json()["id"]

    resposta = client.patch(f"/tarefas/{tarefa_id}", json={"prioridade": "alta"})

    assert resposta.status_code == 422
    assert any("prioridade" in str(erro["loc"]) for erro in resposta.json()["detail"])
