"""Schemas HTTP do módulo de Imuno-histoquímica (aliases camelCase)."""

from typing import Literal

from pydantic import Field

from .reception import PayloadRecepcao


SituacaoFilaIhq = Literal[
    "TODAS",
    "SOLICITADA",
    "EM_EXECUCAO_INTERNA",
    "AGUARDANDO_EXTERNO",
    "RESULTADO_RECEBIDO",
]


class RegistrarChegadaIhqInput(PayloadRecepcao):
    """Código lido na bancada de IHQ: código IH, caso de origem, item material ou etiqueta AGHU."""

    codigo: str = Field(min_length=1, max_length=80)
