# To-Do List API

API REST desenvolvida em Python com FastAPI e Pydantic para gerenciamento de tarefas.

O projeto permite cadastrar, consultar, atualizar integral ou parcialmente, listar e excluir tarefas, além de oferecer filtros, ordenação, paginação e healthcheck.

## Tecnologias utilizadas

- **Python 3.15**
- **FastAPI:** construção da API REST.
- **Pydantic:** validação e estruturação dos dados.
- **Uvicorn:** servidor de desenvolvimento utilizado pelo FastAPI CLI.
- **uv:** gerenciamento de dependências e ambiente virtual.
- **Pytest:** execução dos testes automatizados.
- **pytest-asyncio:** suporte a testes assíncronos.
- **HTTPX:** suporte às requisições durante os testes.
- **Ruff:** lint e formatação do código.
- **Taskipy:** automação dos comandos de desenvolvimento.
- **Sphinx:** geração da documentação técnica a partir das docstrings.

## Funcionalidades

- Cadastro de tarefas.
- Listagem de todas as tarefas.
- Consulta de tarefa por ID.
- Atualização total de tarefas (`PUT`).
- Atualização parcial de tarefas (`PATCH`).
- Exclusão de tarefas.
- Controle de conclusão das tarefas.
- Cadastro de tags.
- Filtro por situação (concluída ou não concluída).
- Filtro por tag.
- Busca por parte do título, sem diferenciar maiúsculas e minúsculas.
- Ordenação crescente e decrescente.
- Paginação dos resultados com total de páginas.
- Consulta de tarefas por período de criação.
- Registro automático das datas de criação e atualização.
- Tratamento centralizado de erros para tarefas inexistentes e períodos inválidos.
- Healthcheck em `GET /health`.
- Logging com o módulo `logging` da biblioteca padrão.

## Estrutura do projeto

```text
.
├── app
│   ├── __init__.py
│   ├── main.py
│   ├── api
│   │   ├── __init__.py
│   │   └── routes
│   │       ├── __init__.py
│   │       ├── health.py
│   │       └── tarefas.py
│   ├── core
│   │   ├── __init__.py
│   │   ├── exceptions.py
│   │   ├── handlers.py
│   │   └── logging.py
│   ├── schemas
│   │   ├── __init__.py
│   │   ├── base.py
│   │   └── tarefa.py
│   └── services
│       ├── __init__.py
│       └── tarefa.py
├── tests
│   ├── conftest.py
│   ├── integration
│   │   ├── test_filtros.py
│   │   ├── test_health.py
│   │   └── test_patch.py
│   ├── unit
│   │   ├── test_exceptions.py
│   │   ├── test_logging.py
│   │   ├── test_schemas.py
│   │   └── test_tarefa_service.py
│   ├── test_atualizar.py
│   ├── test_buscar.py
│   ├── test_criar.py
│   ├── test_excluir.py
│   ├── test_filtrar.py
│   ├── test_listar.py
│   ├── test_ordenar.py
│   └── test_validar.py
├── docs
│   └── source
│       ├── conf.py
│       ├── index.rst
│       ├── architecture.rst
│       ├── installation.rst
│       ├── api.rst
│       └── modules
├── .env.example
├── .gitignore
├── pyproject.toml
├── README.md
└── uv.lock
```

### Organização

- **main.py:** factory `create_app()` com logging, handlers de exceção, registro das rotas e rota raiz.
- **api/routes/:** endpoints HTTP finos para tarefas e healthcheck.
- **core/:** exceções de domínio, handlers globais de erro e configuração de logging.
- **schemas/:** modelos e validação dos dados com Pydantic, incluindo o schema base de PATCH e os filtros de listagem.
- **services/:** regras de negócio e operações sobre as tarefas.
- **tests/:** testes automatizados para verificar endpoints, regras de negócio, filtros, ordenação e validações.

Detalhes de arquitetura e decisões estão em `docs/source/architecture.rst`.

## Comandos de desenvolvimento (Taskipy)

| Comando | Descrição |
| --- | --- |
| `uv run task run` | Inicia o servidor de desenvolvimento |
| `uv run task lint` | Verifica o código com Ruff |
| `uv run task fix` | Corrige automaticamente problemas de lint |
| `uv run task format` | Formata o código com Ruff |
| `uv run task format-check` | Verifica se o código está formatado |
| `uv run task test` | Executa toda a suíte de testes |
| `uv run task test-unit` | Executa apenas testes unitários (`-m unit`) |
| `uv run task test-integration` | Executa apenas testes de integração (`-m integration`) |
| `uv run task quality` | Executa lint, verificação de formatação e testes |
| `uv run task docs` | Gera a documentação HTML com o Sphinx |
| `uv run task docs-clean` | Remove a documentação HTML gerada |

## Instalação e execução

Clone o repositório.

```bash
git clone https://github.com/Rikelry/todo-list.git
```

Acesse a pasta do projeto.

```bash
cd todo-list
```

Instale as dependências:

```bash
uv sync
```

Inicie o servidor de desenvolvimento:

```bash
uv run fastapi dev app/main.py
```

A API estará disponível em:

```text
http://127.0.0.1:8000
```

## Documentação da API

Com a aplicação em execução, a documentação interativa pode ser acessada pelos seguintes endereços:

- **Swagger UI:** http://127.0.0.1:8000/docs
- **ReDoc:** http://127.0.0.1:8000/redoc

Pela documentação, é possível visualizar os endpoints, consultar os parâmetros e realizar requisições diretamente pela interface.

## Documentação técnica (Sphinx)

A documentação técnica é gerada a partir das docstrings do código-fonte com o Sphinx (`autodoc`, `napoleon` e `autosummary`):

```bash
uv run task docs
```

O HTML é gravado em `docs/build/html/` (diretório não versionado). Para limpar a documentação gerada:

```bash
uv run task docs-clean
```

## Endpoints

| Método | Endpoint               | Descrição                         |
| ------ | ---------------------- | --------------------------------- |
| GET    | `/`                    | Rota inicial                      |
| GET    | `/health`              | Healthcheck da aplicação          |
| POST   | `/tarefas`             | Cadastrar tarefa                  |
| GET    | `/tarefas`             | Listar tarefas                    |
| GET    | `/tarefas/{tarefa_id}` | Consultar tarefa por ID           |
| PUT    | `/tarefas/{tarefa_id}` | Atualizar tarefa integralmente    |
| PATCH  | `/tarefas/{tarefa_id}` | Atualizar tarefa parcialmente     |
| DELETE | `/tarefas/{tarefa_id}` | Excluir tarefa                    |

## Modelo de tarefa

Cada tarefa possui os seguintes atributos:

| Campo            | Tipo        | Descrição                          |
| ---------------- | ----------- | ---------------------------------- |
| id               | `int`       | Identificador único                |
| titulo           | `str`       | Título da tarefa                   |
| descricao        | `str`       | Descrição da tarefa                |
| concluida        | `bool`      | Situação da tarefa                 |
| tags             | `list[str]` | Lista de etiquetas                 |
| data_criacao     | `datetime`  | Data e hora de criação             |
| data_atualizacao | `datetime`  | Data e hora da última atualização  |

As datas são geradas automaticamente pela aplicação.

## Atualização parcial (PATCH)

O endpoint `PATCH /tarefas/{tarefa_id}` altera apenas os campos enviados no corpo. Regras:

- O corpo deve conter ao menos um entre `titulo`, `descricao`, `concluida` e `tags`; `{}` retorna `422`.
- Valores `null` explícitos retornam `422`, pois nenhum campo de tarefa é anulável nesta etapa.
- Campos desconhecidos retornam `422` (`extra="forbid"`).
- A data de criação é preservada e a data de atualização é renovada.

Exemplo:

```text
PATCH /tarefas/1
{"concluida": true}
```

## Filtros, ordenação e paginação

O endpoint `GET /tarefas` aceita os seguintes parâmetros:

| Parâmetro   | Descrição                                       |
| ----------- | ----------------------------------------------- |
| concluida   | Filtra tarefas por situação                     |
| tag         | Filtra tarefas por tag                          |
| titulo      | Busca por trecho do título                      |
| ordenar_por | Campo utilizado na ordenação                    |
| ordem       | Ordem crescente (`asc`) ou decrescente (`desc`) |
| pagina      | Número da página                                |
| limite      | Quantidade de tarefas por página                |
| data_inicio | Data inicial de criação                         |
| data_fim    | Data final de criação                           |

Os campos disponíveis para ordenação são:

- `id`
- `titulo`
- `data_criacao`
- `data_atualizacao`

Os filtros podem ser combinados na mesma requisição. Se `data_inicio` for posterior a `data_fim`, a API responde `422`.

### Exemplo de consulta

```text
GET /tarefas?concluida=false&tag=python&ordenar_por=titulo&ordem=asc&pagina=1&limite=10
```

### Formato da resposta paginada

```json
{
  "pagina": 1,
  "limite": 10,
  "total": 2,
  "total_paginas": 1,
  "tarefas": []
}
```

O campo `total_paginas` é `0` quando não há tarefas.

## Tratamento de erros

A API utiliza códigos HTTP para indicar o resultado das operações. Exceções de domínio são traduzidas por handlers globais, mantendo o formato `{"detail": ...}`.

| Código | Descrição                                                       |
| ------ | --------------------------------------------------------------- |
| `200`  | Requisição realizada com sucesso                                |
| `201`  | Tarefa cadastrada com sucesso                                   |
| `204`  | Tarefa excluída com sucesso                                     |
| `404`  | Tarefa não encontrada (`{"detail": "Tarefa não encontrada"}`)   |
| `422`  | Dados, parâmetros ou corpo do PATCH inválidos                   |
| `500`  | Erro interno inesperado, sem exposição de detalhes técnicos     |

## Testes automatizados

O projeto utiliza Pytest para verificar o funcionamento dos endpoints, as regras de negócio, os filtros, a ordenação e o tratamento de erros.

### Organização dos testes

Os testes estão separados por funcionalidade:

| Arquivo                         | Cenários testados                                      |
| ------------------------------- | ------------------------------------------------------ |
| `test_atualizar.py`             | Atualização de tarefas e datas.                        |
| `test_buscar.py`                | Consulta por identificador.                            |
| `test_criar.py`                 | Criação e validação de tarefas.                        |
| `test_excluir.py`               | Exclusão de tarefas.                                   |
| `test_filtrar.py`               | Filtros individuais e combinados.                      |
| `test_listar.py`                | Listagem de tarefas.                                   |
| `test_ordenar.py`               | Ordenação crescente e decrescente.                     |
| `test_validar.py`               | Validação de dados e parâmetros inválidos.             |
| `unit/test_exceptions.py`       | Exceções de domínio e handlers globais.                |
| `unit/test_logging.py`          | Configuração de logging.                               |
| `unit/test_schemas.py`          | Schemas de PATCH, filtros e campos extras.             |
| `unit/test_tarefa_service.py`   | Regras do service de tarefas.                          |
| `integration/test_patch.py`     | Atualização parcial via HTTP e validações.             |
| `integration/test_filtros.py`   | Validação de período e metadados de paginação.         |
| `integration/test_health.py`    | Healthcheck, rota raiz e contrato OpenAPI.             |

O arquivo `conftest.py` contém uma fixture autouse que reinicia o armazenamento em memória antes de cada teste e a fixture `client`, responsável por criar o `TestClient`.

### Executar os testes

Para executar toda a suíte:

```bash
uv run pytest -v
```

Para executar apenas testes unitários ou de integração:

```bash
uv run task test-unit
uv run task test-integration
```

Para executar os testes de um arquivo específico:

```bash
uv run pytest tests/test_criar.py -v
```

### Resultado dos testes

A suíte automatizada conta com **85 testes aprovados**, cobrindo os comportamentos da aplicação.

```text
85 passed
0 failed
```

## Armazenamento dos dados

Os dados são armazenados em memória durante a execução da aplicação. Portanto, as tarefas não são persistidas após o encerramento ou reinicialização do servidor. A persistência em PostgreSQL com SQLAlchemy assíncrono e Alembic está planejada para as próximas etapas.

## Objetivo do projeto

Este projeto foi desenvolvido como atividade prática para consolidar conhecimentos sobre desenvolvimento de APIs REST com Python, utilizando FastAPI, Pydantic e Pytest.

O desenvolvimento contempla operações CRUD, validação de dados, filtros, ordenação, paginação, tratamento de erros, arquitetura em camadas, documentação técnica e testes automatizados.
