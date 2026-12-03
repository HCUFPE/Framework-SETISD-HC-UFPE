"""Regras de negócio da fila de trabalho da Microscopia (somente leitura)."""

from typing import Any

from ..providers.interfaces.reception_provider_interface import ReceptionProviderInterface

TIPO_EXAME_FILA = "HP"
STATUS_FILA = "EM_MICROSCOPIA"
ETAPA_FILA = "MICROSCOPIA"
MATERIAL_NAO_INFORMADO = "Material não informado"


def _resumir_material(solicitacao: dict[str, Any]) -> str:
    """Resume as descrições das amostras, sem repetições e preservando a ordem."""
    descricoes: list[str] = []
    for amostra in solicitacao.get("amostras") or []:
        descricao = str(amostra.get("descricaoMaterial") or "").strip()
        if descricao and descricao not in descricoes:
            descricoes.append(descricao)
    return " · ".join(descricoes) if descricoes else MATERIAL_NAO_INFORMADO


def _elegivel(caso: dict[str, Any]) -> bool:
    """Indica se o caso é trabalho ativo da Microscopia (HP, EM_MICROSCOPIA, etapa MICROSCOPIA)."""
    return (
        caso.get("tipoExame") == TIPO_EXAME_FILA
        and caso.get("status") == STATUS_FILA
        and caso.get("etapaAtual") == ETAPA_FILA
    )


def _item_da_fila(caso: dict[str, Any]) -> dict[str, Any]:
    """Projeta somente os campos necessários à fila, sem expor o payload completo do caso."""
    solicitacao = caso.get("solicitacao") or {}
    return {
        "numeroInterno": caso["numeroInterno"],
        "tipoExame": caso["tipoExame"],
        "codigoSolicitacao": solicitacao.get("codigoSolicitacao"),
        "nomePaciente": solicitacao.get("nomePaciente"),
        "prontuario": solicitacao.get("prontuario"),
        "material": _resumir_material(solicitacao),
        "urgente": bool(caso.get("urgente")),
        "etapaAtualDesde": caso.get("etapaAtualDesde") or caso.get("dataEntradaSap"),
    }


class MicroscopyController:
    """Monta a fila de casos para residentes e patologistas/preceptores."""

    def __init__(self, provider: ReceptionProviderInterface):
        """Recebe o provider de casos já existente; não altera nenhum dado."""
        self.provider = provider

    async def listar_fila(self) -> list[dict[str, Any]]:
        """Lista os casos elegíveis: urgentes primeiro, depois os mais antigos na etapa."""
        casos = await self.provider.listar_casos()
        itens = [_item_da_fila(caso) for caso in casos if _elegivel(caso)]
        # Duas ordenações estáveis: por antiguidade e, depois, urgentes na frente.
        itens.sort(key=lambda item: item["etapaAtualDesde"] or "")
        itens.sort(key=lambda item: not item["urgente"])
        return itens
