"""Schemas Pydantic de usuários."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr


class UsuarioCreate(BaseModel):
    """Dados de entrada para cadastro de um usuário.

    Attributes:
        email: E-mail usado como identificador de login.
        senha: Senha em texto puro, preservada como ``SecretStr`` para não ser
            exposta em representações ou mensagens de erro (8 a 128
            caracteres).

    Notes:
        ``hide_input_in_errors=True`` evita que a biblioteca de validação
        inclua a senha no texto do erro; o handler HTTP também remove o campo
        ``input`` de erros sensíveis antes de responder ``422``.
    """

    model_config = ConfigDict(
        extra="forbid",
        hide_input_in_errors=True,
        str_strip_whitespace=False,
    )

    email: EmailStr
    senha: SecretStr = Field(min_length=8, max_length=128)


class Usuario(BaseModel):
    """Representação pública de um usuário retornada pela API.

    Attributes:
        id: Identificador único.
        email: E-mail normalizado do usuário.
        ativo: Indica se o usuário pode se autenticar.
        data_criacao: Data e hora de criação.
        data_atualizacao: Data e hora da última atualização.

    Notes:
        Nunca inclui ``senha_hash``. ``from_attributes=True`` permite validar
        diretamente o modelo ORM por meio de um schema público.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    ativo: bool
    data_criacao: datetime
    data_atualizacao: datetime
