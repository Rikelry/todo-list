# To-Do List API

API REST desenvolvida em Python com FastAPI e Pydantic para gerenciamento de tarefas, com autenticação JWT (Access/Refresh Tokens), hash Argon2 para senhas e isolamento de tarefas por usuário. Inclui imagem Docker multi-stage sem privilégios, stack de produção com Docker Compose, pipeline de CI no GitHub Actions e documentação técnica com Sphinx/OpenAPI.

O projeto permite cadastrar, consultar, atualizar integral ou parcialmente, listar e excluir tarefas, além de oferecer filtros, ordenação, paginação e healthchecks (`/health` e `/ready`), e de implementar cadastro, login, renovação e logout com rate limiting.

## Tecnologias utilizadas

- **Python 3.15**
- **FastAPI:** construção da API REST.
- **Pydantic:** validação e estruturação dos dados.
- **SQLAlchemy (assíncrono):** mapeamento ORM e acesso ao banco.
- **PostgreSQL 17:** persistência das tarefas.
- **PyJWT:** assinatura e validação dos tokens JWT (HS256/HS384/HS512).
- **pwdlib (Argon2):** hash e verificação das senhas.
- **psycopg 3:** driver PostgreSQL assíncrono.
- **Alembic:** versionamento das migrações do schema.
- **pydantic-settings:** carregamento de configurações do ambiente.
- **Uvicorn:** servidor de desenvolvimento utilizado pelo FastAPI CLI.
- **uv:** gerenciamento de dependências e ambiente virtual.
- **Docker Compose:** PostgreSQL de desenvolvimento/testes, imagem da API e stack de produção.
- **Docker:** imagem multi-stage executada com usuário não root e healthcheck.
- **GitHub Actions:** integração contínua com lint, formatação, testes, docs e integração.
- **Pytest:** execução dos testes automatizados.
- **pytest-asyncio:** suporte a testes assíncronos.
- **HTTPX:** suporte às requisições durante os testes.
- **Ruff:** lint e formatação do código.
- **Taskipy:** automação dos comandos de desenvolvimento.
- **Sphinx:** geração da documentação técnica a partir das docstrings.

## Funcionalidades

- Autenticação: cadastro de usuário (`POST /auth/registrar`, 201 sem tokens), login (`POST /auth/entrar`), renovação de tokens (`POST /auth/renovar`, rotação com revogação em massa ao reutilizar um refresh revogado) e logout (`POST /auth/sair`, 204).
- Refresh Tokens persistidos somente como hash SHA-256; rotação com `SELECT ... FOR UPDATE`.
- Hash Argon2 (threadpool) para senhas; JWT com claims `sub`, `type`, `jti`, `iat`, `exp`.
- Verificação de senha com hash descartável para e-mail inexistente, equalizando o tempo de resposta do login.
- Rate limit em memória nas rotas públicas de autenticação (`429` com `Retry-After`), configurável por `AUTH_RATE_LIMIT_*`.
- Erros `422` em `/auth/*` sem eco de `input` e limites de entrada (textos sem NUL, tags limitadas, `pagina` até 10000, IDs de 32 bits, `refresh_token` até 4096 caracteres).
- Cabeçalhos de segurança, `HSTS` em produção e `Cache-Control: no-store` nas rotas `/auth/`.
- CORS configurável por `CORS_ORIGINS` (sem credenciais) e documentação interativa bloqueada em produção por padrão (`DOCS_ENABLED=true` reativa).
- Validação das configurações no startup e endpoint de prontidão `GET /ready` (consulta `SELECT 1` ao PostgreSQL, com timeout).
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
- Persistência em PostgreSQL com SQLAlchemy assíncrono.
- Migrações de schema versionadas com Alembic.
- Banco de testes separado e efêmero via Docker Compose.
- Healthcheck de liveness em `GET /health` e readiness em `GET /ready`.
- Logging com o módulo `logging` da biblioteca padrão.
- Imagem Docker multi-stage non-root e serviços `api`, `postgres` e `migrate` no Compose.
- CI no GitHub Actions com jobs de qualidade e testes de integração.

## Estrutura do projeto

```text
.
├── .github
│   └── workflows
│       └── ci.yml
├── alembic
│   ├── env.py
│   ├── script.py.mako
│   └── versions
│       ├── 0001_criar_tarefas.py
│       ├── 0002_usuarios_refresh_tokens.py
│       └── 0003_usuario_id_tarefas.py
├── app
│   ├── __init__.py
│   ├── main.py
│   ├── api
│   │   ├── __init__.py
│   │   ├── deps.py
│   │   └── routes
│   │       ├── __init__.py
│   │       ├── auth.py
│   │       ├── health.py
│   │       └── tarefas.py
│   ├── core
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── exceptions.py
│   │   ├── handlers.py
│   │   ├── logging.py
│   │   ├── middleware.py
│   │   ├── rate_limit.py
│   │   └── security.py
│   ├── database
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── session.py
│   │   └── models
│   │       ├── __init__.py
│   │       ├── refresh_token.py
│   │       ├── tarefa.py
│   │       └── usuario.py
│   ├── repositories
│   │   ├── __init__.py
│   │   ├── refresh_token.py
│   │   ├── tarefa.py
│   │   └── usuario.py
│   ├── schemas
│   │   ├── __init__.py
│   │   ├── auth.py
│   │   ├── base.py
│   │   ├── tarefa.py
│   │   └── usuario.py
│   └── services
│       ├── __init__.py
│       ├── auth.py
│       └── tarefa.py
├── tests
│   ├── conftest.py
│   ├── integration
│   ├── unit
│   └── test_*.py
├── docs
│   └── source
│       ├── conf.py
│       ├── index.rst
│       ├── architecture.rst
│       ├── installation.rst
│       ├── deployment.rst
│       ├── api.rst
│       └── modules
├── alembic.ini
├── compose.yaml
├── compose.prod.yaml
├── Dockerfile
├── LICENSE
├── .dockerignore
├── .env.example
├── .gitignore
├── pyproject.toml
├── README.md
└── uv.lock
```

### Organização

- **main.py:** factory `create_app()` com logging, middleware de documentação/segurança, CORS condicional, handlers de exceção, registro das rotas, rota raiz e lifespan que valida configurações e descarta a engine.
- **api/:** rotas HTTP finas e dependência `obter_sessao()`, que cria uma sessão assíncrona exclusiva e fechada por requisição; rotas de tarefas exigem usuário autenticado via `UsuarioAtual`; `/health` e `/ready` para liveness e readiness.
- **core/:** configurações (`pydantic-settings`) com validação de produção, exceções de domínio, handlers globais de erro, configuração de logging, middlewares de segurança/documentação, limitador de tentativas em memória e práticas de segurança (Argon2, JWT, hash SHA-256 de refresh tokens).
- **database/:** engine e `async_sessionmaker` assíncronos, base declarativa e modelos ORM (`TarefaModel`, `UsuarioModel`, `RefreshTokenModel`).
- **repositories/:** `TarefaRepository`, `UsuarioRepository` e `RefreshTokenRepository` com consultas, filtros, ordenação, paginação e operações de persistência, com isolamento por `usuario_id`.
- **schemas/:** modelos e validação dos dados com Pydantic, incluindo o schema base de PATCH, os filtros de listagem, os schemas de usuário e autenticação.
- **services/:** regras de negócio assíncronas, orquestração do repositório e delimitação de transações, incluindo autenticação e rotação de tokens.
- **alembic/:** configuração assíncrona e migrações da tabela `tarefas`, `usuarios`, `refresh_tokens` e `usuario_id` em tarefas.
- **tests/:** testes unitários sem banco e testes de integração com PostgreSQL real.
- **Docker/Compose/CI:** `Dockerfile` multi-stage sem privilégios, `compose.yaml` de desenvolvimento, `compose.prod.yaml` com `migrate` antes da `api` e workflow `.github/workflows/ci.yml`.

Detalhes de arquitetura e decisões estão em `docs/source/architecture.rst`; implantação e operação em `docs/source/deployment.rst`.

## Comandos de desenvolvimento (Taskipy)

| Comando | Descrição |
| --- | --- |
| `uv run task run` | Inicia o servidor de desenvolvimento |
| `uv run task lint` | Verifica o código com Ruff |
| `uv run task fix` | Corrige automaticamente problemas de lint |
| `uv run task format` | Formata o código com Ruff |
| `uv run task format-check` | Verifica se o código está formatado |
| `uv run task test` | Executa toda a suíte de testes |
| `uv run task test-unit` | Executa apenas testes unitários (`-m unit`), sem banco |
| `uv run task test-integration` | Executa apenas testes de integração (`-m integration`) com PostgreSQL real |
| `uv run task db-up` | Sobe o PostgreSQL de desenvolvimento (`postgres`) |
| `uv run task db-down` | Encerra os serviços do Compose |
| `uv run task db-test-up` | Sobe o PostgreSQL efêmero de testes (`postgres_test`) |
| `uv run task db-test-down` | Remove o container de testes |
| `uv run task migrate` | Aplica as migrações Alembic (`alembic upgrade head`) |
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

Crie o arquivo de ambiente local a partir do exemplo e ajuste se necessário:

```bash
cp .env.example .env
```

Suba o PostgreSQL 17 de desenvolvimento e aplique as migrações:

```bash
uv run task db-up
uv run task migrate
```

O serviço `postgres` usa a porta `5432` e um volume persistente. O arquivo `.env` não é versionado; `DATABASE_URL` deve usar o driver assíncrono `postgresql+psycopg://`.

Inicie o servidor de desenvolvimento:

```bash
uv run task run
```

A API estará disponível em:

```text
http://127.0.0.1:8000
```

Para encerrar os serviços do banco:

```bash
uv run task db-down
```

### Execução com Docker Compose

Para subir PostgreSQL e API em contêineres (com migrações aplicadas automaticamente antes do Uvicorn):

```bash
docker compose up -d --build
docker compose logs -f api
```

A API fica disponível em `http://127.0.0.1:8000` e pode ser encerrada com `docker compose down`. A imagem é multi-stage e roda com usuário não root (`UID 10001`); o `HEALTHCHECK` da imagem consulta `/health`.

### Produção

O arquivo `compose.prod.yaml` define os serviços `postgres` (sem porta publicada), `migrate` (executa `alembic upgrade head` e encerra) e `api` (inicia após a migração e usa `/ready` no healthcheck). Defina `POSTGRES_PASSWORD` e `SECRET_KEY` em um arquivo de ambiente não versionado:

```bash
docker compose -f compose.prod.yaml --env-file .env.production up -d --build
```

Em produção, `ENVIRONMENT=production` desabilita `/docs`, `/redoc` e `/openapi.json` por padrão (`DOCS_ENABLED=true` reativa), rejeita chaves secretas de exemplo, adiciona `Strict-Transport-Security` e valida as configurações no startup. Detalhes completos de variáveis, operação, backup e proxy reverso estão em `docs/source/deployment.rst`.

## Documentação da API

Com a aplicação em execução, a documentação interativa pode ser acessada pelos seguintes endereços:

- **Swagger UI:** http://127.0.0.1:8000/docs
- **ReDoc:** http://127.0.0.1:8000/redoc

Pela documentação, é possível visualizar os endpoints, consultar os parâmetros e realizar requisições diretamente pela interface. Em produção, essas rotas respondem `404` por padrão.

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
| GET    | `/health`              | Liveness check (`{"status": "ok"}`) |
| GET    | `/ready`               | Readiness check com `SELECT 1` (200 ou 503) |
| POST   | `/auth/registrar`       | Cadastrar usuário                 |
| POST   | `/auth/entrar`         | Autenticar (emite tokens)        |
| POST   | `/auth/renovar`        | Renovar o par de tokens         |
| POST   | `/auth/sair`           | Encerra a sessão (204)          |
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
| usuario_id      | `int`       | Identificador do usuário dono     |
| titulo           | `str`       | Título da tarefa                   |
| descricao        | `str`       | Descrição da tarefa                |
| concluida        | `bool`      | Situação da tarefa                 |
| tags             | `list[str]` | Lista de etiquetas                 |
| data_criacao     | `datetime`  | Data e hora de criação             |
| data_atualizacao | `datetime`  | Data e hora da última atualização  |

As datas são geradas automaticamente pela aplicação em UTC e armazenadas com timezone no PostgreSQL (`timestamptz`).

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
| `201`  | Tarefa ou usuário cadastrado com sucesso                        |
| `204`  | Tarefa excluída ou logout realizado com sucesso                 |
| `401`  | Sem credenciais Bearer ou token inválido/expirado               |
| `404`  | Tarefa não encontrada (`{"detail": "Tarefa não encontrada"}`) ou rota inexistente |
| `409`  | E-mail já cadastrado                                            |
| `422`  | Dados, parâmetros ou corpo inválidos                            |
| `429`  | Excesso de tentativas em autenticação (com `Retry-After`)       |
| `500`  | Erro interno inesperado, sem exposição de detalhes técnicos     |

## Segurança e limites

- **Autenticação:** rotas de tarefas exigem `Authorization: Bearer <access_token>`; senhas usam Argon2 e Refresh Tokens são persistidos apenas como hash SHA-256.
- **Login sem vazamento de tempo:** para e-mail inexistente, um hash Argon2 descartável é verificado antes de responder `401`.
- **Rate limiting:** `POST /auth/registrar`, `/auth/entrar` e `/auth/renovar` usam janela deslizante em memória por IP e rota (`AUTH_RATE_LIMIT_ENABLED`, `AUTH_RATE_LIMIT_ATTEMPTS`, `AUTH_RATE_LIMIT_WINDOW_SECONDS`). Em múltiplos workers o limite vale por processo.
- **Validação:** schemas usam `extra="forbid"`, removem espaços nas extremidades, rejeitam NUL, limitam tags (até 20 itens de 1 a 50 caracteres), `pagina` (até 10000), ID de tarefa (32 bits) e `refresh_token` (até 4096). Erros `422` em `/auth/*` não ecoam `input`.
- **Cabeçalhos:** `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`; respostas sob `/auth/` recebem `Cache-Control: no-store` e `Pragma: no-cache`; em produção, `Strict-Transport-Security`.
- **CORS:** habilitado apenas com `CORS_ORIGINS` preenchido, sem `allow_credentials`, restrito às origens listadas.
- **Configuração:** `SECRET_KEY` mínima de 32 caracteres, algoritmos JWT restritos a HS256/HS384/HS512, driver assíncrono obrigatório e rejeição de chaves de exemplo em produção.

## Testes automatizados

O projeto utiliza Pytest para verificar o funcionamento dos endpoints, as regras de negócio, os filtros, a ordenação, a persistência e as migrações.

### Organização dos testes

Os testes estão separados entre unitários (sem banco, marcados com `unit`) e de integração (PostgreSQL real, marcados com `integration`):

| Arquivo                              | Cenários testados                                             |
| ------------------------------------ | ------------------------------------------------------------- |
| `test_atualizar.py`                  | Atualização de tarefas e datas via HTTP.                      |
| `test_buscar.py`                     | Consulta por identificador via HTTP.                          |
| `test_criar.py`                      | Criação e validação de tarefas via HTTP.                      |
| `test_excluir.py`                    | Exclusão de tarefas via HTTP.                                 |
| `test_filtrar.py`                    | Filtros individuais e combinados via HTTP.                    |
| `test_listar.py`                     | Listagem de tarefas via HTTP.                                 |
| `test_ordenar.py`                    | Ordenação crescente e decrescente via HTTP.                   |
| `test_validar.py`                    | Validação de dados e parâmetros inválidos via HTTP.           |
| `unit/test_config.py`                | Carregamento, validação e endurecimento de `Settings`.        |
| `unit/test_deps.py`                  | Sessão exclusiva por requisição, fechamento e rollback.       |
| `unit/test_exceptions.py`            | Exceções de domínio, handlers globais e `429`.                |
| `unit/test_lifespan.py`              | Validação de configuração e logging no startup.               |
| `unit/test_logging.py`               | Configuração de logging.                                      |
| `unit/test_models.py`                | Estrutura do modelo ORM e tipos das colunas.                  |
| `unit/test_rate_limit.py`            | Janela deslizante, bloqueio, expiração e limpeza.             |
| `unit/test_schemas.py`               | Schemas de PATCH, filtros, limites e normalização.            |
| `unit/test_security.py`              | Argon2, JWT, hash de refresh token e validações.              |
| `unit/test_tarefa_service.py`        | Regras do service com repositório e sessão falsos.            |
| `unit/test_auth_service.py`         | Regras do service de autenticação e tempo de login constante.  |
| `unit/test_auth_deps.py`            | Dependência `obter_usuario_atual` com sessão falsa.           |
| `unit/test_auth_schemas.py`         | Schemas de usuário e autenticação.                           |
| `integration/test_patch.py`          | Atualização parcial via HTTP e validações.                    |
| `integration/test_filtros.py`        | Validação de período, data final inclusiva e paginação.       |
| `integration/test_health.py`         | Healthchecks, prontidão, rota raiz, docs e contrato OpenAPI.  |
| `integration/test_security_headers.py` | Cabeçalhos de segurança, HSTS, no-store e CORS.             |
| `integration/test_auth_rate_limit.py` | Bloqueio `429`, independência por rota e desativação.        |
| `integration/test_validacao_entradas.py` | Limites de criação/PATCH e rejeição de NUL.               |
| `integration/test_tarefa_repository.py` | Repositório: CRUD, filtros, período, ordenação e paginação. |
| `integration/test_tarefa_service_db.py` | Services com PostgreSQL real, commit, rollback e persistência. |
| `integration/test_migrations.py`     | Alembic: downgrade base, upgrade head, defaults, guard de tarefas sem dono e revisão. |
| `integration/test_auth_http.py`     | Fluxos HTTP de autenticação e segurança.                    |
| `integration/test_auth_concorrencia.py` | Renovação concorrente e revogação em massa no reuso.   |

O arquivo `conftest.py`:

- exige `TEST_DATABASE_URL` para os testes de integração e recusa URLs que não usem `postgresql+psycopg://`, que não apontem para um banco com sufixo `_test` ou que coincidam com `DATABASE_URL`;
- sobe o schema de testes aplicando `alembic upgrade head` uma vez por sessão;
- limpa apenas o banco de testes com `DROP SCHEMA public` e recria o schema antes de aplicar as migrações uma vez por sessão; depois, de cada teste de integração, trunca `refresh_tokens`, `tarefas` e `usuarios` com `RESTART IDENTITY CASCADE`;
- usa uma engine com `NullPool` e disponibiliza as fixtures `sessao_teste` e `client`, que sobrescreve a dependência de sessão para abrir uma sessão nova por requisição.

### Executar os testes

Suba o PostgreSQL de testes (serviço efêmero na porta `5433`, banco `todo_test`) e exporte a URL:

```bash
uv run task db-test-up
export TEST_DATABASE_URL="postgresql+psycopg://todo:todo@localhost:5433/todo_test"
```

Para executar toda a suíte:

```bash
uv run task test
```

Somente testes unitários (não precisa de banco):

```bash
uv run task test-unit
```

Somente integração (requer `TEST_DATABASE_URL` e banco de testes no ar):

```bash
uv run task test-integration
```

Para executar os testes de um arquivo específico:

```bash
uv run pytest tests/test_criar.py -v
```

Para remover o container de testes:

```bash
uv run task db-test-down
```

### Resultado dos testes

A suíte automatizada conta com todos os testes aprovados (unitários e de integração), cobrindo os comportamentos da aplicação, a autenticação, o isolamento por usuário e a persistência PostgreSQL.

```text
288 passed
0 failed
```

O workflow `.github/workflows/ci.yml` executa lint, formatação, testes unitários e build do Sphinx em um job, e os testes de integração contra um PostgreSQL 17 em outro.

## Armazenamento dos dados

As tarefas são persistidas em PostgreSQL 17 via SQLAlchemy assíncrono (`AsyncEngine`, `AsyncSession` e `async_sessionmaker`). Cada requisição recebe uma sessão exclusiva, encerrada ao final, e as escritas são delimitadas por transações explícitas no service. O schema é versionado por migrações Alembic em `alembic/versions/`.

A configuração do banco vem de variáveis de ambiente (`DATABASE_URL` e `TEST_DATABASE_URL`, além das variáveis do Compose), com exemplo em `.env.example`. O banco de desenvolvimento (`postgres`, porta 5432, volume persistente) e o de testes (`postgres_test`, profile `test`, porta 5433, `tmpfs`) são separados e o banco de desenvolvimento nunca é truncado ou recriado pelos testes. Em produção, o `compose.prod.yaml` monta a `DATABASE_URL` interna apontando para o serviço `postgres` e não publica a porta do banco no host.

## Licença

Este projeto está licenciado sob a licença MIT. Consulte o arquivo [LICENSE](LICENSE).

## Objetivo do projeto

Este projeto foi desenvolvido como atividade prática para consolidar conhecimentos sobre desenvolvimento de APIs REST com Python, utilizando FastAPI, Pydantic e Pytest.

O desenvolvimento contempla operações CRUD, validação de dados, filtros, ordenação, paginação, persistência em PostgreSQL com SQLAlchemy assíncrono e Alembic, tratamento de erros, arquitetura em camadas, documentação técnica e testes automatizados.
