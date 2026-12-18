Instalação e configuração
=========================

Pré-requisitos
--------------

- Python 3.15 ou superior.
- `uv <https://docs.astral.sh/uv/>`_ para gerenciamento do ambiente.
- Docker Engine com o plugin Docker Compose para o PostgreSQL local e de
  testes (ou um PostgreSQL 17 acessível com as mesmas variáveis).

Para executar a API também em contêiner, consulte :doc:`deployment`.

Configuração do ambiente
------------------------

Instale as dependências declaradas no ``pyproject.toml``:

.. code-block:: bash

   uv sync

Crie o arquivo local de configuração a partir do exemplo versionado:

.. code-block:: bash

   cp .env.example .env

O arquivo ``.env`` não é versionado e deve conter as credenciais reais do
ambiente local, incluindo ``DATABASE_URL`` no formato assíncrono
``postgresql+psycopg://...`` e ``TEST_DATABASE_URL`` apontando para um banco
cujo nome termine em ``_test``.

Banco de dados PostgreSQL
-------------------------

Suba o PostgreSQL 17 de desenvolvimento com o Docker Compose:

.. code-block:: bash

   uv run task db-up

O serviço ``postgres`` usa a porta 5432 e um volume persistente. Após
alterações no schema, aplique as migrações com o Alembic:

.. code-block:: bash

   uv run task migrate

Para encerrar os serviços:

.. code-block:: bash

   uv run task db-down

O serviço de testes é separado, usa armazenamento efêmero (``tmpfs``), porta
5433 e o banco ``todo_test``:

.. code-block:: bash

   uv run task db-test-up
   export TEST_DATABASE_URL="postgresql+psycopg://todo:todo@localhost:5433/todo_test"
   uv run task test
   uv run task db-test-down

Execução
--------

Inicie o servidor de desenvolvimento:

.. code-block:: bash

   uv run task run

A API fica disponível em ``http://127.0.0.1:8000``.

Testes e qualidade
------------------

.. code-block:: bash

   uv run task test-unit         # testes unitários, sem banco
   uv run task test-integration  # requer TEST_DATABASE_URL e PostgreSQL de testes
   uv run task test              # suíte completa
   uv run task lint              # análise estática com Ruff
   uv run task format            # formatação com Ruff
   uv run task quality           # lint + verificação de formatação + testes

Os testes de integração exigem ``TEST_DATABASE_URL`` definida. A fixture recusa
URLs sem o driver assíncrono, bancos sem o sufixo ``_test`` ou que coincidam
com ``DATABASE_URL``, aplica as migrações Alembic no banco de testes e trunca a
tabela ``tarefas`` com ``RESTART IDENTITY`` antes de cada teste.

Documentação
------------

Gere a documentação HTML com o Sphinx:

.. code-block:: bash

   uv run task docs

O resultado é gravado em ``docs/build/html/``. Para remover a documentação
gerada:

.. code-block:: bash

   uv run task docs-clean
