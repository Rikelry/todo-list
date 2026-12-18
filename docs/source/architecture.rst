Arquitetura
===========

Estrutura atual do código
-------------------------

O pacote ``app`` concentra a aplicação:

``app/main.py``
   Instancia a aplicação FastAPI e registra o roteador de tarefas.

``app/routers/``
   Define os endpoints HTTP e traduz erros de negócio em respostas HTTP.

``app/schemas/``
   Define os modelos Pydantic de entrada e saída da API.

``app/services/``
   Concentra as regras de negócio e a manipulação dos dados das tarefas.

Fluxo de uma requisição
-----------------------

``Requisição HTTP → router → service → schema → resposta JSON``

A persistência em memória será substituída por PostgreSQL com SQLAlchemy
assíncrono nas próximas etapas.
