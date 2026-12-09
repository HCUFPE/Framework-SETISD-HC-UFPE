"""Schemas de entrada do cadastro de máscaras de texto."""

from pydantic import Field

from .reception import PayloadRecepcao


class MascaraInput(PayloadRecepcao):
    """Máscara com lacunas `{{nome}}` ou `{{nome: opção 1 | opção 2}}`."""

    nome: str = Field(max_length=120)
    tipo_material: str = Field(max_length=120)
    texto: str = Field(max_length=20000)


class SituacaoMascaraInput(PayloadRecepcao):
    """Desativação lógica (ou reativação)."""

    ativo: bool
