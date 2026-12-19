"""Configuração do Sphinx para a documentação técnica da Todo List API."""

from __future__ import annotations

import os
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

# Valores fictícios usados apenas para permitir que o autodoc importe os módulos
# durante a geração da documentação, sem exigir um arquivo .env real e sem
# executar nenhuma operação externa (banco de dados, rede etc.).
os.environ.setdefault("SECRET_KEY", "docs-only-secret-com-mais-de-32-caracteres")
os.environ.setdefault("ENVIRONMENT", "docs")
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://todo:todo@localhost:5432/todo",
)

_pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))

project = "Todo List API"
author = "Rikelry"
copyright = f"2026, {author}"
release = _pyproject["project"]["version"]

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.autosummary",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
]

autodoc_typehints = "description"
autodoc_member_order = "bysource"
autosummary_generate = True

napoleon_google_docstring = True
napoleon_numpy_docstring = False
napoleon_attr_annotations = True

exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]
language = "pt_BR"
html_theme = "alabaster"
