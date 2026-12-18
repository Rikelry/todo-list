Instalação e configuração
=========================

Pré-requisitos
--------------

- Python 3.15 ou superior.
- `uv <https://docs.astral.sh/uv/>`_ para gerenciamento do ambiente.

Configuração do ambiente
------------------------

Instale as dependências declaradas no ``pyproject.toml``:

.. code-block:: bash

   uv sync

Crie o arquivo local de configuração a partir do exemplo versionado:

.. code-block:: bash

   cp .env.example .env

O arquivo ``.env`` não é versionado e deve conter as credenciais reais do
ambiente local.

Execução
--------

Inicie o servidor de desenvolvimento:

.. code-block:: bash

   uv run task run

A API fica disponível em ``http://127.0.0.1:8000``.

Testes e qualidade
------------------

.. code-block:: bash

   uv run task test       # suíte completa
   uv run task lint       # análise estática com Ruff
   uv run task format     # formatação com Ruff
   uv run task quality    # lint + verificação de formatação + testes

Documentação
------------

Gere a documentação HTML com o Sphinx:

.. code-block:: bash

   uv run task docs

O resultado é gravado em ``docs/build/html/``. Para remover a documentação
gerada:

.. code-block:: bash

   uv run task docs-clean
