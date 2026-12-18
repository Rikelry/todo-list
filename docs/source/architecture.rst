Arquitetura
===========

Estrutura atual do código
-------------------------

O pacote ``app`` está organizado em camadas com responsabilidades únicas:

``app/main.py``
   Cria a aplicação com a factory ``create_app()``, configura o logging,
   registra os handlers globais de exceção, inclui os roteadores e declara a
   rota raiz ``/``. Expõe ``app.main:app`` para o Uvicorn, o FastAPI CLI, o
   ``TestClient`` e o autodoc do Sphinx.

``app/api/routes/``
   Define os endpoints HTTP de tarefas (``tarefas.py``) e o healthcheck
   (``health.py``). As rotas são finas: recebem dados já validados, chamam o
   service e devolvem o resultado. Nenhuma rota levanta ``HTTPException`` nem
   contém regra de negócio.

``app/core/``
   Centraliza componentes transversais:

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
     ``extra="forbid"`` e ``Tarefa`` usa ``from_attributes=True``.

``app/services/tarefa.py``
   Concentra as regras de negócio das tarefas: filtros combináveis, ordenação,
   paginação com cálculo de ``total_paginas``, atualização total (PUT),
   atualização parcial (PATCH), exclusão física e geração de identificadores e
   datas. Sinaliza recursos inexistentes levantando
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

``Requisição HTTP → rota (app/api/routes) → service (app/services) → schema (app/schemas) → resposta JSON``

Em caso de erro de negócio, o service levanta uma exceção derivada de
``AppError``; o handler registrado em ``app/core/handlers.py`` a converte em
JSON com o campo ``detail`` e o status HTTP correspondente. Erros de
validação do Pydantic e de parâmetros são respondidos pelo FastAPI com HTTP
422.

Persistência e etapas futuras
-----------------------------

Nesta etapa o armazenamento das tarefas continua em memória, no escopo do
módulo ``app.services.tarefa``. A partir da Etapa 3 ele será substituído por
PostgreSQL com SQLAlchemy assíncrono e Alembic, preservando as assinaturas e
regras dos services. A autenticação JWT e o isolamento por usuário entram na
Etapa 5; categorias, prioridade e data de vencimento também ficam para as
etapas seguintes, quando houver banco e usuário autenticado.
