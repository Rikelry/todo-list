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
        A verificação continua sendo um liveness check simples do processo:
        não consulta o banco de dados nem altera o contrato ``{"status": "ok"}``.
    """
    return {"status": "ok"}
