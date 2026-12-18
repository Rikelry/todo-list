Referência da API
=================

A documentação interativa da API é gerada automaticamente pelo FastAPI a
partir dos schemas Pydantic e das rotas declaradas:

- Swagger UI: ``/docs``
- ReDoc: ``/redoc``
- Especificação OpenAPI (JSON): ``/openapi.json``

As tarefas são persistidas em PostgreSQL via SQLAlchemy assíncrono. As datas
``data_criacao`` e ``data_atualizacao`` são registradas em UTC (``timestamptz``).

Endpoints
---------

.. list-table::
   :header-rows: 1

   * - Método
     - Rota
     - Descrição
   * - GET
     - ``/``
     - Mensagem inicial da API
   * - GET
     - ``/health``
     - Verifica se a aplicação está no ar (``{"status": "ok"}``)
   * - GET
     - ``/tarefas``
     - Lista tarefas com filtros, ordenação e paginação
   * - POST
     - ``/tarefas``
     - Cadastra uma tarefa
   * - GET
     - ``/tarefas/{tarefa_id}``
     - Consulta uma tarefa por identificador
   * - PUT
     - ``/tarefas/{tarefa_id}``
     - Atualiza integralmente uma tarefa
   * - PATCH
     - ``/tarefas/{tarefa_id}``
     - Atualiza apenas os campos informados
   * - DELETE
     - ``/tarefas/{tarefa_id}``
     - Exclui uma tarefa

Códigos HTTP
------------

.. list-table::
   :header-rows: 1

   * - Código
     - Significado
   * - ``200``
     - Consulta, atualização total ou parcial realizada com sucesso
   * - ``201``
     - Tarefa cadastrada com sucesso
   * - ``204``
     - Tarefa excluída com sucesso
   * - ``404``
     - Tarefa não encontrada (``{"detail": "Tarefa não encontrada"}``)
   * - ``422``
     - Dados, parâmetros ou corpo do PATCH inválidos
   * - ``500``
     - Erro interno inesperado, sem exposição de detalhes técnicos

Atualização parcial (PATCH)
---------------------------

O corpo do ``PATCH`` aceita apenas os campos ``titulo``, ``descricao``,
``concluida`` e ``tags``, todos opcionais. Regras:

- É obrigatório enviar ao menos um campo; ``{}`` resulta em HTTP 422.
- Campos omitidos permanecem com o valor atual.
- Valores ``null`` explícitos são rejeitados com HTTP 422, pois nenhum campo de
  tarefa é anulável nesta etapa. O schema base ``PatchSchema`` permite declarar
  exceções via ``campos_nullaveis`` para futuras associações opcionais, como
  ``categoria_id``.
- Campos desconhecidos são rejeitados com HTTP 422 (``extra="forbid"``), assim
  como nos schemas de criação e atualização total.

Listagem de tarefas
-------------------

O ``GET /tarefas`` aceita os parâmetros ``concluida``, ``tag``, ``titulo``,
``ordenar_por``, ``ordem``, ``pagina``, ``limite``, ``data_inicio`` e
``data_fim``, validados pelo schema ``TarefaFiltros``. Se ``data_inicio`` for
posterior a ``data_fim``, a API responde HTTP 422 no formato padrão de
validação do Pydantic.

A resposta inclui os metadados ``pagina``, ``limite``, ``total``,
``total_paginas`` (``0`` quando não há resultados) e a lista ``tarefas``.
