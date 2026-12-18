"""Testes de integração de validação de filtros e metadados de paginação."""

import pytest

pytestmark = pytest.mark.integration


def test_periodo_com_data_inicio_posterior_retorna_422(client):
    resposta = client.get(
        "/tarefas", params={"data_inicio": "2026-12-10", "data_fim": "2026-12-01"}
    )

    assert resposta.status_code == 422
    assert any(
        "data_inicio não pode ser posterior a data_fim" in erro["msg"]
        for erro in resposta.json()["detail"]
    )


def test_periodo_com_datas_iguais_e_permitido(client):
    resposta = client.get(
        "/tarefas", params={"data_inicio": "2026-12-01", "data_fim": "2026-12-01"}
    )

    assert resposta.status_code == 200
    assert resposta.json()["total"] == 0


def test_listagem_vazia_retorna_total_paginas_zero(client):
    resposta = client.get("/tarefas")

    assert resposta.status_code == 200
    assert resposta.json()["total_paginas"] == 0


def test_listagem_retorna_total_paginas(client):
    for numero in range(3):
        client.post("/tarefas", json={"titulo": f"Tarefa {numero}"})

    primeira_pagina = client.get("/tarefas", params={"limite": 2, "pagina": 1})
    ultima_pagina = client.get("/tarefas", params={"limite": 2, "pagina": 2})

    assert primeira_pagina.status_code == 200
    assert primeira_pagina.json()["total"] == 3
    assert primeira_pagina.json()["total_paginas"] == 2
    assert len(primeira_pagina.json()["tarefas"]) == 2

    assert ultima_pagina.status_code == 200
    assert ultima_pagina.json()["total_paginas"] == 2
    assert len(ultima_pagina.json()["tarefas"]) == 1


def test_data_fim_maxima_nao_gera_erro(client):
    resposta = client.get("/tarefas", params={"data_fim": "9999-12-31"})

    assert resposta.status_code == 200
    assert resposta.json()["total"] == 0


def test_pagina_acima_do_maximo_retorna_422(client):
    resposta = client.get("/tarefas", params={"pagina": 10_001})

    assert resposta.status_code == 422


def test_tarefa_id_acima_do_maximo_retorna_422(client):
    resposta = client.get("/tarefas/2147483648")

    assert resposta.status_code == 422
