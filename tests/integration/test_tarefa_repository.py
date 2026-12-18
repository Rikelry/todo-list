"""Testes de integração do repositório de tarefas com PostgreSQL real."""

from datetime import UTC, date, datetime
from types import SimpleNamespace

import pytest
from app.database.models import TarefaModel, UsuarioModel
from app.repositories.tarefa import TarefaRepository
from app.repositories.usuario import UsuarioRepository
from app.schemas.tarefa import TarefaFiltros
from sqlalchemy import func, select

pytestmark = pytest.mark.integration


async def _criar_usuario(sessao, email: str) -> UsuarioModel:
    """Insere um usuário extra diretamente pelo repositório."""
    agora = datetime.now(UTC)
    modelo = UsuarioModel(
        email=email,
        senha_hash="hash-ficticio-de-teste",
        ativo=True,
        data_criacao=agora,
        data_atualizacao=agora,
    )
    async with sessao.begin():
        criado = await UsuarioRepository(sessao).criar(modelo)
    return SimpleNamespace(id=criado.id, email=criado.email)


async def _inserir_tarefa(
    sessao,
    usuario_id: int,
    *,
    titulo: str,
    descricao: str = "",
    concluida: bool = False,
    tags: list[str] | None = None,
    data_criacao: datetime | None = None,
) -> TarefaModel:
    """Insere uma tarefa diretamente pelo repositório para preparar o cenário."""
    agora = datetime.now(UTC)
    criada_em = data_criacao or agora
    modelo = TarefaModel(
        usuario_id=usuario_id,
        titulo=titulo,
        descricao=descricao,
        concluida=concluida,
        tags=list(tags or []),
        data_criacao=criada_em,
        data_atualizacao=criada_em,
    )
    repositorio = TarefaRepository(sessao)
    async with sessao.begin():
        return await repositorio.criar(modelo)


async def _listar(
    sessao,
    usuario_id: int,
    filtros: TarefaFiltros,
    deslocamento: int = 0,
    limite: int = 100,
) -> tuple[list[TarefaModel], int]:
    """Executa a listagem do repositório dentro de uma transação."""
    repositorio = TarefaRepository(sessao)
    async with sessao.begin():
        return await repositorio.listar(
            filtros,
            usuario_id,
            deslocamento,
            limite,
        )


async def test_repositorio_cria_busca_atualiza_e_remove(
    sessao_teste,
    usuario_teste,
):
    repositorio = TarefaRepository(sessao_teste)

    criada = await _inserir_tarefa(
        sessao_teste,
        usuario_teste.id,
        titulo="Estudar SQLAlchemy",
        descricao="Persistência",
        tags=["python", "banco"],
    )

    assert criada.id == 1
    assert criada.usuario_id == usuario_teste.id

    async with sessao_teste.begin():
        encontrada = await repositorio.buscar_por_id(criada.id, usuario_teste.id)
        assert encontrada is not None
        assert encontrada.titulo == "Estudar SQLAlchemy"
        assert encontrada.tags == ["python", "banco"]

        encontrada.titulo = "Estudar SQLAlchemy 2"
        encontrada.concluida = True
        await repositorio.salvar(encontrada)

    async with sessao_teste.begin():
        atualizada = await repositorio.buscar_por_id(criada.id, usuario_teste.id)
        assert atualizada is not None
        assert atualizada.titulo == "Estudar SQLAlchemy 2"
        assert atualizada.concluida is True

        await repositorio.remover(atualizada)

    async with sessao_teste.begin():
        assert await repositorio.buscar_por_id(criada.id, usuario_teste.id) is None


async def test_repositorio_combina_filtros_case_insensitive(
    sessao_teste,
    usuario_teste,
):
    await _inserir_tarefa(
        sessao_teste,
        usuario_teste.id,
        titulo="Estudar Python",
        tags=["Python", "Backend"],
        concluida=False,
    )
    await _inserir_tarefa(
        sessao_teste,
        usuario_teste.id,
        titulo="Revisar FastAPI",
        tags=["FastAPI"],
        concluida=True,
    )
    await _inserir_tarefa(
        sessao_teste,
        usuario_teste.id,
        titulo="Estudar Java",
        tags=["Java"],
        concluida=False,
    )

    itens, total = await _listar(
        sessao_teste,
        usuario_teste.id,
        TarefaFiltros(concluida=False, tag="PYTHON", titulo="python"),
    )

    assert total == 1
    assert [item.titulo for item in itens] == ["Estudar Python"]


async def test_repositorio_tag_nao_casa_com_trecho_parcial(
    sessao_teste,
    usuario_teste,
):
    await _inserir_tarefa(
        sessao_teste,
        usuario_teste.id,
        titulo="Estudar Python",
        tags=["python"],
    )

    itens, total = await _listar(
        sessao_teste,
        usuario_teste.id,
        TarefaFiltros(tag="pyt"),
    )

    assert total == 0
    assert itens == []


async def test_repositorio_titulo_trata_caracteres_especiais_como_literais(
    sessao_teste,
    usuario_teste,
):
    await _inserir_tarefa(
        sessao_teste,
        usuario_teste.id,
        titulo="Estudar 100% Python",
    )
    await _inserir_tarefa(
        sessao_teste,
        usuario_teste.id,
        titulo="Estudar 100X Python",
    )

    itens, total = await _listar(
        sessao_teste,
        usuario_teste.id,
        TarefaFiltros(titulo="100%"),
    )

    assert total == 1
    assert [item.titulo for item in itens] == ["Estudar 100% Python"]


async def test_repositorio_filtra_periodo_inclusivo_em_utc(
    sessao_teste,
    usuario_teste,
):
    primeiro_dia = datetime(2026, 12, 1, 0, 0, 0, tzinfo=UTC)
    meio_do_mes = datetime(2026, 12, 15, 12, 0, 0, tzinfo=UTC)
    ultimo_dia = datetime(2026, 12, 31, 23, 59, 59, 999999, tzinfo=UTC)

    await _inserir_tarefa(
        sessao_teste,
        usuario_teste.id,
        titulo="Primeiro",
        data_criacao=primeiro_dia,
    )
    await _inserir_tarefa(
        sessao_teste,
        usuario_teste.id,
        titulo="Meio",
        data_criacao=meio_do_mes,
    )
    await _inserir_tarefa(
        sessao_teste,
        usuario_teste.id,
        titulo="Último",
        data_criacao=ultimo_dia,
    )

    itens_periodo, total_periodo = await _listar(
        sessao_teste,
        usuario_teste.id,
        TarefaFiltros(
            data_inicio=date(2026, 12, 1),
            data_fim=date(2026, 12, 31),
        ),
    )
    itens_um_dia, total_um_dia = await _listar(
        sessao_teste,
        usuario_teste.id,
        TarefaFiltros(
            data_inicio=date(2026, 12, 1),
            data_fim=date(2026, 12, 1),
        ),
    )
    itens_ultimo_dia, _ = await _listar(
        sessao_teste,
        usuario_teste.id,
        TarefaFiltros(
            data_inicio=date(2026, 12, 31),
            data_fim=date(2026, 12, 31),
        ),
    )

    assert total_periodo == 3
    assert len(itens_periodo) == 3
    assert total_um_dia == 1
    assert [item.titulo for item in itens_um_dia] == ["Primeiro"]
    assert [item.titulo for item in itens_ultimo_dia] == ["Último"]


async def test_repositorio_ordena_e_pagina_com_total_correto(
    sessao_teste,
    usuario_teste,
):
    for titulo in ("Zebra", "Abacaxi", "Macaco"):
        await _inserir_tarefa(sessao_teste, usuario_teste.id, titulo=titulo)

    filtros = TarefaFiltros(ordenar_por="titulo", ordem="asc")
    primeira_pagina, total = await _listar(
        sessao_teste,
        usuario_teste.id,
        filtros,
        deslocamento=0,
        limite=2,
    )
    segunda_pagina, total_segunda = await _listar(
        sessao_teste,
        usuario_teste.id,
        filtros,
        deslocamento=2,
        limite=2,
    )

    assert total == 3
    assert total_segunda == 3
    assert [item.titulo for item in primeira_pagina] == ["Abacaxi", "Macaco"]
    assert [item.titulo for item in segunda_pagina] == ["Zebra"]


async def test_repositorio_ordena_por_id_decrescente(sessao_teste, usuario_teste):
    for titulo in ("Primeira", "Segunda", "Terceira"):
        await _inserir_tarefa(sessao_teste, usuario_teste.id, titulo=titulo)

    itens, total = await _listar(
        sessao_teste,
        usuario_teste.id,
        TarefaFiltros(ordenar_por="id", ordem="desc"),
    )

    assert total == 3
    assert [item.id for item in itens] == [3, 2, 1]


async def test_repositorio_consulta_existencia_de_tarefa_por_id(
    sessao_teste,
    usuario_teste,
):
    await _inserir_tarefa(sessao_teste, usuario_teste.id, titulo="Existente")

    async with sessao_teste.begin():
        resultado = await sessao_teste.execute(
            select(TarefaModel).where(TarefaModel.id == 1)
        )
        assert resultado.scalar_one().titulo == "Existente"


async def test_repositorio_isola_busca_listagem_e_total_por_usuario(
    sessao_teste,
    usuario_teste,
):
    outro_usuario = await _criar_usuario(sessao_teste, "outro@exemplo.com")
    tarefa_um = await _inserir_tarefa(
        sessao_teste,
        usuario_teste.id,
        titulo="Do primeiro",
        concluida=False,
    )
    tarefa_dois = await _inserir_tarefa(
        sessao_teste,
        usuario_teste.id,
        titulo="Do primeiro também",
        concluida=False,
    )
    await _inserir_tarefa(
        sessao_teste,
        outro_usuario.id,
        titulo="Do segundo",
        concluida=False,
    )

    repositorio = TarefaRepository(sessao_teste)
    async with sessao_teste.begin():
        assert await repositorio.buscar_por_id(tarefa_um.id, outro_usuario.id) is None
        assert (
            await repositorio.buscar_por_id(tarefa_dois.id, usuario_teste.id)
            is not None
        )

    itens_primeiro, total_primeiro = await _listar(
        sessao_teste,
        usuario_teste.id,
        TarefaFiltros(),
    )
    itens_segundo, total_segundo = await _listar(
        sessao_teste,
        outro_usuario.id,
        TarefaFiltros(),
    )

    assert total_primeiro == 2
    assert [item.titulo for item in itens_primeiro] == [
        "Do primeiro",
        "Do primeiro também",
    ]
    assert total_segundo == 1
    assert [item.titulo for item in itens_segundo] == ["Do segundo"]

    async with sessao_teste.begin():
        total_global = (
            await sessao_teste.execute(select(func.count()).select_from(TarefaModel))
        ).scalar_one()
    assert total_global == 3
