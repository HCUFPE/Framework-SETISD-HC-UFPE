"""Schemas HTTP da bancada do Processamento técnico (aliases camelCase como na Recepção)."""

from pydantic import Field

from .reception import PayloadRecepcao


class CasoProcessamentoInput(PayloadRecepcao):
    """Caso da bancada (lâminas sugeridas e conclusão); o número interno tem barra e vai no corpo."""

    numero_interno: str = Field(min_length=1, max_length=40)


class NovaLaminaInput(PayloadRecepcao):
    """Lâmina avulsa sob um cassete: nova lâmina ou coloração a mais (código do catálogo, ex.: HE, GIEMSA)."""

    numero_interno: str = Field(min_length=1, max_length=40)
    codigo_cassete: str = Field(min_length=1, max_length=80)
    coloracao: str = Field(min_length=1, max_length=40)
