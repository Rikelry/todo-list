import pytest
from app.main import app
from app.services import tarefa as tarefa_service
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def limpar_armazenamento():
    """Reinicia o armazenamento em memória das tarefas antes de cada teste."""
    tarefa_service.tarefas.clear()
    tarefa_service.proximo_id = 1
    yield


@pytest.fixture
def client():
    """Cria um TestClient da aplicação FastAPI para os testes de integração."""
    with TestClient(app) as test_client:
        yield test_client
