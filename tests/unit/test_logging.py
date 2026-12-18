"""Testes unitários da configuração de logging."""

import logging

import pytest
from app.core.logging import configure_logging

pytestmark = pytest.mark.unit


def test_configure_logging_aplica_nivel_explicito():
    try:
        configure_logging("DEBUG")

        raiz = logging.getLogger()
        assert raiz.level == logging.DEBUG
        assert raiz.handlers
    finally:
        configure_logging("INFO")


def test_configure_logging_le_nivel_da_variavel_de_ambiente(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "warning")

    try:
        configure_logging()

        assert logging.getLogger().level == logging.WARNING
    finally:
        configure_logging("INFO")
