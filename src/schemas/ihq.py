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

StatusAnticorpoRodada = Literal["SOLICITADO", "EXECUTADO", "PENDENTE", "CANCELADO"]


class RegistrarChegadaIhqInput(PayloadRecepcao):
    """Código lido na bancada de IHQ: código IH, caso de origem, item material ou etiqueta AGHU."""

    codigo: str = Field(min_length=1, max_length=80)


class CriarRodadaIhqInput(PayloadRecepcao):
    """Criação de rodada interna em execução sob o mesmo código `IH-XXXX/AA`."""

    codigo_interno_ihq: str = Field(min_length=1, max_length=40)
    blocos_selecionados: list[str] = Field(default_factory=list)
    anticorpo_ids: list[int] = Field(default_factory=list)
    observacao: str | None = Field(default=None, max_length=2000)


class AnticorpoRodadaEdicaoInput(PayloadRecepcao):
    """Atualização técnica de um anticorpo na rodada (sem campo diagnóstico positivo/negativo)."""

    anticorpo_id: int = Field(ge=1)
    status: StatusAnticorpoRodada = "SOLICITADO"
    observacao_tecnica: str | None = Field(default=None, max_length=1000)


class AtualizarRodadaIhqInput(PayloadRecepcao):
    """Edição de rodada interna `EM_EXECUCAO`, com remoção lógica de anticorpos."""

    codigo_interno_ihq: str = Field(min_length=1, max_length=40)
    rodada_id: int = Field(ge=1)
    blocos_selecionados: list[str] | None = None
    observacao: str | None = Field(default=None, max_length=2000)
    anticorpos: list[AnticorpoRodadaEdicaoInput] | None = None
    remover_anticorpo_ids: list[int] = Field(default_factory=list)


class ConcluirRodadaIhqInput(PayloadRecepcao):
    """Conclusão de rodada interna quando todos os anticorpos ativos foram tratados."""

    codigo_interno_ihq: str = Field(min_length=1, max_length=40)
    rodada_id: int = Field(ge=1)
    observacao: str | None = Field(default=None, max_length=2000)


class ConcluirExameIhqInput(PayloadRecepcao):
    """Conclusão técnica da IHQ: retorna o complemento à Microscopia sem alterar o HP."""

    codigo_interno_ihq: str = Field(min_length=1, max_length=40)
    observacao_tecnica: str | None = Field(default=None, max_length=4000)
