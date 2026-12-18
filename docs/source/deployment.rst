Implantação e operação
======================

A aplicação é empacotada em uma imagem Docker multi-stage e pode ser executada
localmente com o ``compose.yaml`` (desenvolvimento) ou com o
``compose.prod.yaml`` (produção). A integração contínua é executada pelo
GitHub Actions em ``.github/workflows/ci.yml``.

Imagem Docker
-------------

O ``Dockerfile`` possui dois estágios:

- **builder**: usa ``python:3.15-slim-bookworm`` e o binário do ``uv`` para
  instalar somente as dependências de produção (``uv sync --frozen --no-dev``)
  em ``/app/.venv``.
- **runtime**: copia o virtualenv, o pacote ``app``, ``alembic`` e
  ``alembic.ini``. O processo roda com o usuário sem privilégios ``app``
  (UID/GID ``10001``) e com ``PYTHONDONTWRITEBYTECODE`` e
  ``PYTHONUNBUFFERED`` habilitados.

A imagem expõe a porta ``8000``, inicia o Uvicorn com
``uvicorn app.main:app --host 0.0.0.0 --port 8000`` e define um
``HEALTHCHECK`` contra ``GET /health``. O ``.dockerignore`` mantém fora da
imagem testes, documentação gerada, caches e arquivos ``.env``.

Para construir e inspecionar a imagem localmente:

.. code-block:: bash

   docker build -t todo-list-api:local .
   docker run --rm --env-file .env -p 8000:8000 todo-list-api:local

Desenvolvimento com Docker Compose
----------------------------------

O ``compose.yaml`` define:

- ``postgres``: PostgreSQL 17 com volume persistente e healthcheck.
- ``api``: imagem construída do ``Dockerfile``, na porta ``8000``, que aguarda o
  PostgreSQL ficar saudável, aplica ``alembic upgrade head`` e inicia o Uvicorn.
- ``postgres_test``: banco efêmero de testes no profile ``test`` (porta 5433).

Suba a API e o banco:

.. code-block:: bash

   docker compose up -d --build
   docker compose logs -f api

A API fica disponível em ``http://127.0.0.1:8000``. Para encerrar:

.. code-block:: bash

   docker compose down

Para subir apenas o PostgreSQL de desenvolvimento use
``uv run task db-up`` (ou ``docker compose up -d postgres``). Os testes de
integração continuam usando o serviço efêmero ``postgres_test`` descrito em
:doc:`installation`.

Verificações de saúde
---------------------

- ``GET /health``: liveness check simples do processo, sem consultar o banco;
  responde ``200`` com ``{"status": "ok"}``.
- ``GET /ready``: readiness check que executa ``SELECT 1`` com timeout de 2
  segundos; responde ``200`` com ``{"status": "ready"}`` ou ``503`` com
  ``{"status": "unavailable"}`` quando o PostgreSQL não responde.

O ``HEALTHCHECK`` da imagem usa ``/health``. O Compose de produção usa
``/ready`` como healthcheck do serviço ``api``. Use ``/ready`` em sondas de
prontidão do orquestrador e ``/health`` como sonda de vivacidade.

Produção
--------

O ``compose.prod.yaml`` descreve o stack de produção:

- ``postgres``: PostgreSQL 17 sem porta publicada no host, com volume
  persistente e healthcheck.
- ``migrate``: executa ``alembic upgrade head`` uma única vez, com
  ``restart: "no"``, aguardando o banco ficar saudável.
- ``api``: construída do mesmo ``Dockerfile``, com ``ENVIRONMENT=production``,
  inicia após a conclusão bem-sucedida de ``migrate``, publica a porta
  configurável ``API_PORT`` (padrão ``8000``) e usa ``/ready`` no healthcheck.

Variáveis obrigatórias e recomendadas
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Crie um arquivo de ambiente fora do versionamento (por exemplo,
``.env.production``) com:

.. code-block:: ini

   # Obrigatórias no compose de produção
   POSTGRES_USER=todo
   POSTGRES_PASSWORD=uma-senha-forte-sem-caracteres-especiais
   POSTGRES_DB=todo
   SECRET_KEY=gere-com-openssl-rand-hex-32

   # Opcionais (valores padrão entre parênteses)
   API_PORT=8000
   LOG_LEVEL=INFO
   JWT_ALGORITHM=HS256            # HS256, HS384 ou HS512
   ACCESS_TOKEN_EXPIRE_MINUTES=30
   REFRESH_TOKEN_EXPIRE_DAYS=7
   DOCS_ENABLED=false             # true reativa /docs, /redoc e /openapi.json
   AUTH_RATE_LIMIT_ENABLED=true
   AUTH_RATE_LIMIT_ATTEMPTS=10
   AUTH_RATE_LIMIT_WINDOW_SECONDS=60
   CORS_ORIGINS=https://app.exemplo.com

Notas sobre a configuração:

- ``SECRET_KEY`` deve ter pelo menos 32 caracteres; ``openssl rand -hex 32``
  gera um valor adequado. Com ``ENVIRONMENT=production``, chaves de exemplo
  conhecidas (como a do ``.env.example``) são rejeitadas no startup.
- ``POSTGRES_PASSWORD`` é interpolada na ``DATABASE_URL`` interna do Compose.
  Use caracteres seguros para URL (letras, números, ``-`` e ``_``) ou
  percent-encode caracteres reservados.
- ``DATABASE_URL`` é montada pelo Compose apontando para o host interno
  ``postgres``, com o driver ``postgresql+psycopg://``.
- A documentação interativa fica desabilitada por padrão em produção. Só use
  ``DOCS_ENABLED=true`` se realmente precisar expor ``/docs``, ``/redoc`` e
  ``/openapi.json``.
- ``CORS_ORIGINS`` aceita origens separadas por vírgula, sem credenciais
  (``allow_credentials=False``). Vazio desabilita o CORS.
- Os limites de tentativas de autenticação (``AUTH_RATE_LIMIT_*``) usam janela
  deslizante em memória, por IP e rota, no processo da API. Em múltiplos
  workers ou réplicas o limite é aplicado por processo; para um limite global
  seria necessário um armazenamento compartilhado, fora do escopo atual.

Suba o stack de produção:

.. code-block:: bash

   docker compose -f compose.prod.yaml --env-file .env.production up -d --build
   docker compose -f compose.prod.yaml --env-file .env.production ps
   docker compose -f compose.prod.yaml --env-file .env.production logs -f api

Atualizações e operação
~~~~~~~~~~~~~~~~~~~~~~~

Para atualizar a aplicação, reconstrua a imagem e recrie os serviços; o
serviço ``migrate`` aplica as migrações pendentes antes de a nova ``api``
iniciar:

.. code-block:: bash

   docker compose -f compose.prod.yaml --env-file .env.production up -d --build

Para encerrar sem remover o volume do PostgreSQL:

.. code-block:: bash

   docker compose -f compose.prod.yaml --env-file .env.production down

O volume ``postgres_data`` mantém os dados entre reinícios. Faça backups
periódicos com ``pg_dump`` (por exemplo, via ``docker compose ... exec
postgres pg_dump -U todo todo > backup.sql``). Nunca versione o arquivo de
ambiente de produção.

Atrás de um proxy reverso, termine TLS no proxy (por exemplo, Nginx ou
Traefik) e publique apenas a porta do proxy, mantendo a ``api`` na rede
interna. O cabeçalho ``Strict-Transport-Security`` é enviado quando
``ENVIRONMENT=production``. O rate limit usa o IP da conexão; se houver proxy,
garanta que o encaminhamento de cabeçalhos confiáveis esteja configurado de
forma coerente entre proxy e Uvicorn, sem confiar em cabeçalhos arbitrários de
clientes.

Endurecimento HTTP
------------------

Comportamentos ativos em todos os ambientes:

- Cabeçalhos de segurança nas respostas: ``X-Content-Type-Options: nosniff``,
  ``X-Frame-Options: DENY``, ``Referrer-Policy: no-referrer`` e
  ``Permissions-Policy`` restritivas.
- ``Cache-Control: no-store`` e ``Pragma: no-cache`` em respostas de rotas sob
  ``/auth/``.
- CORS restrito às origens de ``CORS_ORIGINS``, sem credenciais.
- Validação das configurações no startup: configuração inválida impede a
  inicialização.

Em produção, além dos itens acima, ``Strict-Transport-Security`` é adicionado
e a documentação interativa fica desabilitada por padrão.

Integração contínua (GitHub Actions)
------------------------------------

O workflow ``.github/workflows/ci.yml`` executa em ``push`` para ``main`` e em
``pull_request``:

- **qualidade**: instala Python 3.15 e dependências com ``uv``, roda
  ``ruff check``, verificação de formatação, testes unitários e build do
  Sphinx;
- **integracao**: sobe um serviço PostgreSQL 17 na porta 5433 com o banco
  ``todo_test``, exporta ``TEST_DATABASE_URL`` e executa os testes de
  integração (as migrações são aplicadas pelo ``conftest.py``).
