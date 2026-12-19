"""Testes unitários do ciclo de vida da aplicação."""

import app.main as main_module
import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.unit


def test_startup_falha_quando_configuracao_e_invalida(monkeypatch):
    def settings_invalidas():
        raise RuntimeError("configuração inválida")

    monkeypatch.setattr(main_module, "get_settings", settings_invalidas)

    with (
        pytest.raises(RuntimeError, match="configuração inválida"),
        TestClient(main_module.app),
    ):
        pass


def test_startup_aplica_nivel_de_log_das_settings(monkeypatch):
    chamadas: list[str | None] = []

    class SettingsFalsa:
        log_level = "DEBUG"
        environment = "test"

    def registrar_nivel(level: str | None = None) -> None:
        chamadas.append(level)

    monkeypatch.setattr(main_module, "get_settings", lambda: SettingsFalsa())
    monkeypatch.setattr(main_module, "configure_logging", registrar_nivel)

    with TestClient(main_module.app):
        pass

    assert chamadas == ["DEBUG"]
