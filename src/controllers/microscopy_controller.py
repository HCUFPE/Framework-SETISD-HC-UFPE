"""Regras de negócio das filas da Microscopia e da aprovação do parecer (somente leitura)."""

from typing import Any

from ..providers.interfaces.reception_provider_interface import ReceptionProviderInterface

TIPO_EXAME_FILA = "HP"
STATUS_FILA = "EM_MICROSCOPIA"
ETAPA_FILA = "MICROSCOPIA"
# Fila do patologista: pareceres enviados aguardando revisão (add-microscopy-opinion-review).
STATUS_FILA_APROVACAO = "AGUARDANDO_APROVACAO"
ETAPA_FILA_APROVACAO = "APROVACAO"
MATERIAL_NAO_INFORMADO = "Material não informado"


def _resumir_material(solicitacao: dict[str, Any]) -> str:
    """Resume as descrições das amostras, sem repetições e preservando a ordem."""
    descricoes: list[str] = []
    for amostra in solicitacao.get("amostras") or []:
        descricao = str(amostra.get("descricaoMaterial") or "").strip()
        if descricao and descricao not in descricoes:
            descricoes.append(descricao)
    return " · ".join(descricoes) if descricoes else MATERIAL_NAO_INFORMADO


def _elegivel(caso: dict[str, Any], status: str = STATUS_FILA, etapa: str = ETAPA_FILA) -> bool:
    """Indica se o caso HP está no status e na etapa da fila (por padrão, a da Microscopia)."""
    return (
        caso.get("tipoExame") == TIPO_EXAME_FILA
        and caso.get("status") == status
        and caso.get("etapaAtual") == etapa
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
        return await self._fila(STATUS_FILA, ETAPA_FILA)

    async def listar_fila_aprovacao(self) -> list[dict[str, Any]]:
        """Casos HP com parecer aguardando revisão do patologista, na mesma ordem e projeção."""
        return await self._fila(STATUS_FILA_APROVACAO, ETAPA_FILA_APROVACAO)

    async def _fila(self, status: str, etapa: str) -> list[dict[str, Any]]:
        """Filtra, projeta e ordena os casos de uma fila."""
        casos = await self.provider.listar_casos()
        itens = [_item_da_fila(caso) for caso in casos if _elegivel(caso, status, etapa)]
        # Duas ordenações estáveis: por antiguidade e, depois, urgentes na frente.
        itens.sort(key=lambda item: item["etapaAtualDesde"] or "")
        itens.sort(key=lambda item: not item["urgente"])
        return itens
