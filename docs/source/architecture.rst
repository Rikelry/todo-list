Arquitetura
===========

Estrutura atual do código
-------------------------

O pacote ``app`` está organizado em camadas com responsabilidades únicas:

``app/main.py``
   Cria a aplicação com a factory ``create_app()``, configura o logging,
   registra os handlers globais de exceção, inclui os roteadores, declara a
   rota raiz ``/`` e gerencia o ciclo de vida assíncrono (``lifespan``) para
   descartar a engine de banco no encerramento. Expõe ``app.main:app`` para o
   Uvicorn, o FastAPI CLI, o ``TestClient`` e o autodoc do Sphinx.

``app/api/``
   Define a camada de entrada HTTP:

   - ``deps.py``: dependência ``obter_sessao()`` que abre uma ``AsyncSession``
     nova e exclusiva por requisição, garante ``rollback`` em caso de
     exceção e fecha a sessão ao final, nunca compartilhando sessões entre
     requisições. Também expõe o esquema ``HTTPBearer`` ``Bearer`` e a
     dependência ``obter_usuario_atual()`` que valida o Access Token Bearer,
     carrega o usuário ativo e abre uma transação na sessão compartilhada
     para a consulta.
   - ``routes/auth.py``: endpoints de cadastro, login, renovação e logout.
     As rotas são finas e delegam ao service.
   - ``routes/tarefas.py``: endpoints REST de tarefas protegidos por
     ``UsuarioAtual``; todas as operações usam o identificador do usuário
     autenticado.
   - ``routes/health.py``: liveness em ``GET /health`` (``{"status": "ok"}``,
     sem consultar o banco) e readiness em ``GET /ready``, que executa
     ``SELECT 1`` com timeout curto e responde ``503`` quando o banco não
     responde.

``app/core/``
   Centraliza componentes transversais:

   - ``config.py``: ``Settings`` (``pydantic-settings``) carrega
     ``ENVIRONMENT``, ``LOG_LEVEL``, ``SECRET_KEY``, ``JWT_ALGORITHM``,
     ``ACCESS_TOKEN_EXPIRE_MINUTES``, ``REFRESH_TOKEN_EXPIRE_DAYS``,
     ``DATABASE_URL``, ``DOCS_ENABLED``, ``AUTH_RATE_LIMIT_*`` e
     ``CORS_ORIGINS`` de variáveis de ambiente e do arquivo ``.env``,
     validando o driver assíncrono ``postgresql+psycopg://``, a chave secreta
     mínima de 32 caracteres e a allowlist de algoritmos HMAC. Em produção,
     chaves de exemplo conhecidas são rejeitadas no startup. A instância é
     criada de forma preguiçosa por ``get_settings()``. ``ConfiguracaoInicial``
     lê apenas ``CORS_ORIGINS`` para montar middlewares sem exigir as demais
     variáveis durante importações de ferramentas e documentação.
   - ``middleware.py``: ``ControleDocumentacaoMiddleware`` bloqueia ``/docs``,
     ``/redoc`` e ``/openapi.json`` quando a documentação não está habilitada
     (padrão em produção); ``CabecalhosSegurancaMiddleware`` adiciona
     cabeçalhos de segurança, ``HSTS`` em produção e ``no-store``/``no-cache``
     em respostas sob ``/auth/``.
   - ``rate_limit.py``: ``LimitadorTentativas`` com janela deslizante em
     memória por IP e rota, exposto como dependência FastAPI nas rotas públicas
     de autenticação e configurável por ``AUTH_RATE_LIMIT_*``. Excedentes
     recebem ``429`` com ``Retry-After``.
   - ``security.py``: hash Argon2 (versões síncronas e assíncronas em
     threadpool), criação e validação de JWT com claims ``sub``, ``type``,
     ``jti``, ``iat`` e ``exp``; o Refresh Token é identificado no banco
     apenas pelo hash SHA-256 hexadecimal.
   - ``exceptions.py``: exceções de domínio ``AppError``,
     ``NaoEncontradoError``, ``TarefaNaoEncontradaError``,
     ``NaoAutenticadoError``, ``TokenInvalidoError``, ``CredenciaisInvalidasError``,
     ``RefreshTokenInvalidoError`` e ``UsuarioJaCadastradoError``. As exceções
     de autenticação carregam o cabeçalho ``WWW-Authenticate: Bearer``.
   - ``handlers.py``: ``register_exception_handlers()`` traduz ``AppError``
     em ``JSONResponse`` com o ``status_code`` e o ``detail`` da exceção,
     remove o campo ``input`` dos erros de validação em campos sensíveis
     (senha, refresh_token, access_token) e converte qualquer exceção não
     tratada em HTTP 500 genérico, registrando apenas método, caminho e tipo
     do erro no log.
   - ``logging.py``: ``configure_logging()`` usa o módulo ``logging`` da
     biblioteca padrão com ``dictConfig``, formato padronizado e nível lido de
     ``LOG_LEVEL`` (padrão ``INFO``).

``app/database/``
   Camada de persistência com SQLAlchemy assíncrono:

   - ``base.py``: ``Base`` declarativa com convenção de nomes de constraints
     (``NAMING_CONVENTION``) para manter as migrações previsíveis.
   - ``session.py``: criação preguiçosa e em cache da ``AsyncEngine`` e do
     ``async_sessionmaker`` com ``expire_on_commit=False`` e
     ``autoflush=False``; ``dispose_engine()`` encerra o pool e limpa os caches.
   - ``models/tarefa.py``: modelo ORM ``TarefaModel`` mapeado para a tabela
     ``tarefas``, com ``id`` serial, ``usuario_id`` (FK para ``usuarios`` com
     ``ON DELETE CASCADE`` e índice), ``titulo`` (100), ``descricao``
     (500), ``concluida`` booleana, ``tags`` como ``text[]`` e as datas
     ``data_criacao``/``data_atualizacao`` em ``timestamptz`` (UTC).
   - ``models/usuario.py``: modelo ORM ``UsuarioModel`` mapeado para a
     tabela ``usuarios``, com ``email`` único (255) e ``senha_hash``
     (texto).
   - ``models/refresh_token.py``: modelo ORM ``RefreshTokenModel`` mapeado
     para a tabela ``refresh_tokens``, com ``usuario_id`` (FK para
     ``usuarios`` com ``ON DELETE CASCADE``) e ``token_hash`` único
     (64 caracteres hexadecimais), além de ``data_expiracao`` e
     ``revogado_em``.

``app/repositories/``
   Contém ``TarefaRepository``, ``UsuarioRepository`` e
   ``RefreshTokenRepository``, responsáveis apenas por consultas e operações
   de banco: inserir, buscar por ID, listar com filtros/ordenação/paginação,
   salvar e remover, sempre usando ``flush``. As consultas de tarefas são
   isoladas pelo ``usuario_id`` proprietário; o repositório de Refresh
   Tokens busca por hash SHA-256 e suporta ``SELECT ... FOR UPDATE`` para
   serializar renovações concorrentes. Não contém regras de negócio nem
   tratamento de recurso inexistente. Os filtros de título, tag e período
   preservam a semântica da API diretamente no PostgreSQL (busca
   case-insensitive com caracteres tratados como literais e período inclusivo
   em UTC).

``app/schemas/``
   Modelos Pydantic de entrada e saída:

   - ``base.py``: ``PatchSchema`` concentra as regras de atualização parcial
     (corpo não vazio e rejeição de ``null`` em campos não anuláveis), com o
     conjunto ``campos_nullaveis`` para associações opcionais futuras, como
     ``categoria_id``.
   - ``tarefa.py``: ``TarefaBase``, ``TarefaCreate``, ``TarefaUpdate``,
     ``TarefaPatch``, ``Tarefa``, ``TarefaFiltros`` e ``TarefaListResponse``.
     ``TarefaFiltros`` agrupa os parâmetros de consulta e valida que
     ``data_inicio <= data_fim``. Os schemas de entrada usam
     ``extra="forbid"`` e ``Tarefa`` usa ``from_attributes=True`` para converter
     o modelo ORM em resposta sem alterar o contrato HTTP.
   - ``usuario.py``: ``UsuarioCreate`` (e-mail ``EmailStr``, senha
     ``SecretStr`` com 8 a 128 caracteres) e ``Usuario`` (público, sem
     senha nem hash).
   - ``auth.py``: ``LoginRequest``, ``RenovarRequest``, ``SairRequest`` e
     ``TokenResponse``. Campos de senha/token usam ``SecretStr``,
     ``extra="forbid"`` e ``hide_input_in_errors=True``; o handler HTTP
     remove o campo ``input`` dos erros em campos sensíveis.

``app/services/``
   Concentra as regras de negócio das tarefas e da autenticação:

   - ``tarefa.py``: filtros combináveis, ordenação, paginação com cálculo
     de ``total_paginas``, atualização total (PUT), atualização parcial
     (PATCH), exclusão física, geração de identificadores/datas e delimitação
     de transações com ``async with sessao.begin()`` (commit ao final e
     rollback automático em erro). Sinaliza recursos inexistentes levantando
     ``TarefaNaoEncontradaError``.
   - ``auth.py``: cadastro, login, emissão de Access/Refresh Tokens,
     rotação com lock e revogação em massa ao reutilizar um refresh
     revogado, logout e verificação de senha em threadpool. O Refresh Token
     é persistido somente como hash SHA-256.

Por que não existe ``controllers/``?
------------------------------------

As rotas do FastAPI já desempenham o papel de camada de entrada: validam
corpo, query e path via Pydantic, chamam o service e serializam a resposta.
Uma camada ``controllers`` adicional conteria apenas repasses, aumentando o
número de arquivos sem adicionar regra. As regras de negócio ficam nos
services e a tradução de erros para HTTP fica nos handlers globais.

Fluxo de uma requisição
-----------------------

``Requisição HTTP → rota (app/api/routes) → service (app/services) → repositório (app/repositories) → PostgreSQL → modelo ORM → schema Pydantic → resposta JSON``

A sessão é fornecida por ``app/api/deps.py`` com uma instância nova por
requisição, encerrada ao final (inclusive em erro). Em caso de erro de
negócio, o service levanta uma exceção derivada de ``AppError``; o handler registrado
em ``app/core/handlers.py`` a converte em JSON com o campo ``detail`` e o status
HTTP correspondente. Erros de validação do Pydantic e de parâmetros são
respondidos pelo handler customizado com HTTP 422, sem ecoar senhas ou tokens
em ``input``. Erros de autenticação (401) carregam ``WWW-Authenticate:
Bearer``.

Migrações e configuração do banco
---------------------------------

O schema é versionado com Alembic em modo assíncrono:

- ``alembic.ini`` configura o diretório ``alembic/`` e deixa a URL a cargo do
  ambiente.
- ``alembic/env.py`` importa ``Base.metadata`` e os modelos, resolve
  ``DATABASE_URL`` via ``Settings`` quando ``sqlalchemy.url`` não é informada e
  executa as migrações com ``run_sync`` sobre uma engine assíncrona.
- ``alembic/versions/0001_criar_tarefas.py`` cria a tabela ``tarefas`` com
  defaults e chave primária; ``downgrade`` remove a tabela.
- ``alembic/versions/0002_usuarios_refresh_tokens.py`` cria as tabelas
  ``usuarios`` e ``refresh_tokens``.
- ``alembic/versions/0003_usuario_id_tarefas.py`` adiciona
  ``usuario_id`` (não nulo, FK para ``usuarios`` com ``ON DELETE CASCADE``
  e índice) à tabela ``tarefas``. A migração verifica transacionalmente que a
  tabela está vazia; caso contrário aborta de forma segura sem remover dados.

O ``compose.yaml`` fornece o PostgreSQL 17 de desenvolvimento (serviço
``postgres``, porta 5432, volume persistente), o serviço ``api`` construído a
partir do ``Dockerfile`` multi-stage com usuário não root (porta 8000, aplica
migrações antes de iniciar o Uvicorn) e um serviço separado e efêmero
de testes (``postgres_test``, profile ``test``, porta 5433, banco
``todo_test``). O ``compose.prod.yaml`` descreve o stack de produção com
``postgres`` sem porta publicada, serviço ``migrate`` executado antes da
``api`` e healthcheck contra ``/ready``. Os testes de integração exigem
``TEST_DATABASE_URL`` apontando
para um banco com sufixo ``_test``, recriam o schema do banco de testes
aplicando as migrações e truncam as tabelas da aplicação
(``usuarios``, ``refresh_tokens``, ``tarefas``) com ``RESTART IDENTITY
CASCADE`` antes de cada teste, sem tocar no banco de desenvolvimento.

A integração contínua em ``.github/workflows/ci.yml`` executa lint,
formatação, testes unitários e build do Sphinx em um job, e testes de
integração contra um serviço PostgreSQL 17 em outro. Detalhes de imagem,
produção e operação estão em :doc:`deployment`.

Persistência e etapas futuras
-----------------------------

As tarefas são persistidas em PostgreSQL desde a Etapa 3, agora com isolamento
por usuário (``usuario_id``). A autenticação JWT, o hash Argon2 e a
persistência de Refresh Tokens apenas como hash SHA-256 foram implementadas
na Etapa 4. Categorias, prioridade e data de vencimento permanecem para
etapas seguintes, quando houver usuário autenticado.
