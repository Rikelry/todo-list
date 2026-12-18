"""Schemas base reutilizáveis para validação de entrada."""

from typing import ClassVar, Self

from pydantic import BaseModel, ConfigDict, model_validator


class PatchSchema(BaseModel):
    """Base para schemas de atualização parcial (PATCH).

    Centraliza as regras comuns a todos os endpoints de atualização parcial:
    pelo menos um campo deve ser informado e valores explicitamente nulos só
    são aceitos para campos declarados como anuláveis em ``campos_nullaveis``.

    Attributes:
        campos_nullaveis: Conjunto de nomes de campos que aceitam ``null``
            explícito para limpar o valor. Campos opcionais que representam
            associações opcionais (como um futuro ``categoria_id``) devem ser
            listados aqui.

    Notes:
        Campos fora de ``campos_nullaveis`` continuam opcionais (podem ser
        omitidos), mas rejeitam ``null`` explícito com ``422``.
    """

    model_config = ConfigDict(extra="forbid")

    campos_nullaveis: ClassVar[frozenset[str]] = frozenset()

    @model_validator(mode="after")
    def validar_campos_do_patch(self) -> Self:
        """Valida a presença de campos e a nulabilidade explícita.

        Returns:
            PatchSchema: A própria instância, quando válida.

        Raises:
            ValueError: Quando o corpo está vazio ou contém ``null`` em campo
                não anulável. O Pydantic converte o erro em ``422`` no
                FastAPI.
        """
        if not self.model_fields_set:
            raise ValueError("Informe ao menos um campo para atualização")

        campos_nulos_invalidos = sorted(
            campo
            for campo in self.model_fields_set
            if getattr(self, campo) is None and campo not in self.campos_nullaveis
        )
        if campos_nulos_invalidos:
            campos = ", ".join(campos_nulos_invalidos)
            raise ValueError(f"Campos que não aceitam valor nulo: {campos}")

        return self
