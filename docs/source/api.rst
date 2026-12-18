Referência da API
=================

A documentação interativa da API é gerada automaticamente pelo FastAPI a
partir dos schemas Pydantic e das rotas declaradas:

- Swagger UI: ``/docs``
- ReDoc: ``/redoc``
- Especificação OpenAPI (JSON): ``/openapi.json``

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
   * - DELETE
     - ``/tarefas/{tarefa_id}``
     - Exclui uma tarefa
