"""Rotas de healthcheck da aplicação."""

from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    summary="Verifica a saúde da aplicação",
    response_description="Status da aplicação",
)
def health_check() -> dict[str, str]:
    """Indica que o processo da API está saudável.

    Returns:
        dict[str, str]: Objeto ``{"status": "ok"}``.

    Notes:
        Nesta etapa a verificação garante apenas que a aplicação está no ar.
        A checagem de conectividade com o banco de dados será incorporada na
        Etapa 3, quando o PostgreSQL passar a fazer parte da aplicação.
    """
    return {"status": "ok"}
