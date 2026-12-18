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
     nova e exclusiva por requisição, garante ``rollback`` em caso de exceção
     e fecha a sessão ao final, nunca compartilhando sessões entre requisições.
   - ``routes/tarefas.py``: endpoints REST de tarefas que recebem a sessão via
     ``Depends`` e delegam ao service. As rotas são finas: recebem dados já
     validados, chamam o service assíncrono e devolvem o resultado. Nenhuma
     rota levanta ``HTTPException``, contém SQL ou regra de negócio.
   - ``routes/health.py``: healthcheck de liveness em ``GET /health``,
     retornando ``{"status": "ok"}`` sem consultar o banco.

``app/core/``
   Centraliza componentes transversais:

   - ``config.py``: ``Settings`` (``pydantic-settings``) carrega
     ``ENVIRONMENT``, ``LOG_LEVEL`` e ``DATABASE_URL`` de variáveis de ambiente
     e do arquivo ``.env``, validando o driver assíncrono
     ``postgresql+psycopg://``. A instância é criada de forma preguiçosa por
     ``get_settings()``.
   - ``exceptions.py``: exceções de domínio ``AppError``, ``NaoEncontradoError``
     e ``TarefaNaoEncontradaError`` (HTTP 404 com ``detail``
     ``"Tarefa não encontrada"``).
   - ``handlers.py``: ``register_exception_handlers()`` traduz ``AppError`` em
     ``JSONResponse`` com o ``status_code`` e o ``detail`` da exceção, e converte
     qualquer exceção não tratada em HTTP 500 genérico, registrando o traceback
     no log sem expor detalhes internos.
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
     ``tarefas``, com ``id`` serial, ``titulo`` (100), ``descricao`` (500),
     ``concluida`` booleana, ``tags`` como ``text[]`` e as datas
     ``data_criacao``/``data_atualizacao`` em ``timestamptz`` (UTC), com
     defaults definidos também no banco.

``app/repositories/``
   Contém ``TarefaRepository``, responsável apenas por consultas e operações de
   banco: inserir, buscar por ID, listar com filtros/ordenação/paginação,
   salvar e remover, sempre usando ``flush``. Não contém regras de negócio nem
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

``app/services/tarefa.py``
   Concentra as regras de negócio das tarefas e orquestra o repositório em
   funções assíncronas: filtros combináveis, ordenação, paginação com cálculo
   de ``total_paginas``, atualização total (PUT), atualização parcial (PATCH),
   exclusão física, geração de identificadores/datas e delimitação de
   transações com ``async with sessao.begin()`` (commit ao final e rollback
   automático em erro). Sinaliza recursos inexistentes levantando
   ``TarefaNaoEncontradaError``.

Por que não existe ``controllers/``?
------------------------------------

As rotas do FastAPI já desempenham o papel de camada de entrada: validam
corpo, query e path via Pydantic, chamam o service e serializam a resposta.
Uma camada ``controllers/`` adicional conteria apenas repasses, aumentando o
número de arquivos sem adicionar regra. As regras de negócio ficam nos
services e a tradução de erros para HTTP fica nos handlers globais.

Fluxo de uma requisição
-----------------------

``Requisição HTTP → rota (app/api/routes) → service (app/services) → repositório (app/repositories) → PostgreSQL → modelo ORM → schema Pydantic → resposta JSON``

A sessão é fornecida por ``app/api/deps.py`` com uma instância nova por
requisição, encerrada ao final (inclusive em erro). Em caso de erro de negócio,
o service levanta uma exceção derivada de ``AppError``; o handler registrado
em ``app/core/handlers.py`` a converte em JSON com o campo ``detail`` e o status
HTTP correspondente. Erros de validação do Pydantic e de parâmetros são
respondidos pelo FastAPI com HTTP 422.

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

O ``compose.yaml`` fornece o PostgreSQL 17 de desenvolvimento (serviço
``postgres``, porta 5432, volume persistente) e um serviço separado e efêmero
de testes (``postgres_test``, profile ``test``, porta 5433, banco
``todo_test``). Os testes de integração exigem ``TEST_DATABASE_URL`` apontando
para um banco com sufixo ``_test``, aplicam as migrações e truncam apenas a
tabela de testes com ``RESTART IDENTITY``, sem tocar no banco de
desenvolvimento.

Persistência e etapas futuras
-----------------------------

As tarefas são persistidas em PostgreSQL desde a Etapa 3, substituindo o
armazenamento em memória. A autenticação JWT e o isolamento por usuário entram
na Etapa 5; categorias, prioridade e data de vencimento permanecem para etapas
seguintes, quando houver usuário autenticado.
