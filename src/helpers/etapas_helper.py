"""
Helpers de etapas do exame e formatação de laudos (RF008, RF014).
==================================================================
Calcula a trilha de etapas por tipo/caminho do exame para o cabeçalho unificado
e aplica a regra "idem amostra 1" para exames com múltiplos frascos.
"""

from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.exame import (
    ETAPA_ARQUIVO,
    ETAPA_CANCELADO,
    ETAPA_CONGELACAO,
    ETAPA_ESTORNADO,
    ETAPA_IHQ,
    ETAPA_MICROSCOPIA,
    Exame,
)
from ..models.macroscopia_processamento import FluxoExame

ROTULOS_ETAPAS: Dict[str, str] = {
    "RECEPCAO": "Recepção",
    "CONGELACAO": "Congelação",
    "MACROSCOPIA": "Macroscopia",
    "PROCESSAMENTO": "Processamento",
    "IHQ": "IHQ",
    "MICROSCOPIA": "Microscopia",
    "LAUDO": "Laudo",
    "COPIADO_AGHU": "Copiado para o AGHU",
    "ARQUIVO": "Arquivo",
}

_FLUXO_PARA_TRILHA: Dict[str, str] = {
    "MACROSCOPIA": "MACROSCOPIA",
    "AGUARDANDO_PROCESSAMENTO": "PROCESSAMENTO",
    "PROCESSAMENTO": "PROCESSAMENTO",
    "AGUARDANDO_MICROSCOPIA": "MICROSCOPIA",
    "MICROSCOPIA": "MICROSCOPIA",
    "IHQ": "IHQ",
    "LAUDO": "LAUDO",
    "ARQUIVO": "ARQUIVO",
}


def caminho_do_exame(
    tipo: str,
    caminho_externo: Optional[str] = None,
) -> List[str]:
    """Retorna a sequência oficial de etapas de acordo com o tipo e origem do exame (RF008, RF022)."""
    if tipo == "CO":
        return ["RECEPCAO", "CONGELACAO", "LAUDO", "COPIADO_AGHU"]
    if caminho_externo == "REVISAO":
        return ["RECEPCAO", "MICROSCOPIA", "LAUDO", "ARQUIVO"]
    if tipo == "IHQ":
        return ["RECEPCAO", "IHQ", "MICROSCOPIA", "LAUDO", "ARQUIVO"]
    if tipo in ("CG", "CCV"):
        return ["RECEPCAO", "PROCESSAMENTO", "MICROSCOPIA", "LAUDO", "ARQUIVO"]
    return ["RECEPCAO", "MACROSCOPIA", "PROCESSAMENTO", "MICROSCOPIA", "LAUDO", "ARQUIVO"]


def construir_etapas_exame(
    tipo: str,
    etapa_atual: str,
    caminho_externo: Optional[str] = None,
    etapa_fluxo: Optional[str] = None,
    laudo_situacao: Optional[str] = None,
    laudo_copiado_aghu: bool = False,
    etapas_realizadas_fora: Optional[Sequence[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Constrói a lista de etapas para o cabeçalho do exame com `feita` e `atual`.
    """
    caminho = caminho_do_exame(tipo, caminho_externo)
    fora = set(etapas_realizadas_fora or ())

    etapa_efetiva = _FLUXO_PARA_TRILHA.get(etapa_fluxo or "", _FLUXO_PARA_TRILHA.get(etapa_atual, etapa_atual))
    if etapa_atual == "ARQUIVO":
        etapa_efetiva = "ARQUIVO"
    elif etapa_efetiva == "MICROSCOPIA" and laudo_situacao == "APROVADO":
        etapa_efetiva = "LAUDO"

    if etapa_efetiva not in caminho:
        etapa_efetiva = caminho[0]

    indice_atual = caminho.index(etapa_efetiva)
    resultado: List[Dict[str, Any]] = []
    for idx, etapa in enumerate(caminho):
        concluida = idx < indice_atual or etapa_efetiva == "ARQUIVO" or (etapa in fora and idx <= indice_atual)
        if etapa == "LAUDO" and laudo_situacao == "APROVADO":
            concluida = True
        if etapa == "COPIADO_AGHU" and laudo_copiado_aghu:
            concluida = True

        rotulo = ROTULOS_ETAPAS.get(etapa, etapa.capitalize())
        if etapa in fora:
            rotulo = f"{rotulo} (fora)"

        atual = (idx == indice_atual) and etapa_efetiva != "ARQUIVO"
        resultado.append(
            {
                "etapa": etapa,
                "rotulo": rotulo,
                "feita": bool(concluida),
                "atual": bool(atual),
            }
        )
    return resultado


def formatar_laudo_com_idem(
    texto: Optional[str],
    amostras: Sequence[Dict[str, Any]],
) -> str:
    """
    Aplica a regra 'idem amostra 1' quando há múltiplos frascos (RF014).

    Se o exame possui 2 ou mais amostras e o texto ainda não referencia as amostras
    individualmente, a descrição/conclusão fica na amostra 1 e as demais recebem
    'Idem amostra 1.'.
    """
    base = (texto or "").strip()
    if not base or len(amostras) <= 1:
        return base
    if "idem amostra 1" in base.lower():
        return base

    linhas = [f"Amostra 1 ({_descricao_amostra(amostras[0])}):", base]
    for amostra in amostras[1:]:
        num = amostra.get("numero_amostra") or amostra.get("numero")
        linhas.append(f"\nAmostra {num} ({_descricao_amostra(amostra)}):\nIdem amostra 1.")
    return "\n".join(linhas)


def _descricao_amostra(amostra: Dict[str, Any]) -> str:
    return (
        amostra.get("descricao_informada")
        or amostra.get("descricao_material")
        or amostra.get("material")
        or amostra.get("sigla_exame")
        or "Material"
    )


async def contar_abas_filas(db: AsyncSession) -> List[Dict[str, Any]]:
    """Conta exames ativos por setor para as abas superiores das filas."""
    etapa_efetiva = func.coalesce(FluxoExame.etapa_atual, Exame.etapa_atual)
    linhas = (
        await db.execute(
            select(Exame.tipo, Exame.etapa_atual, etapa_efetiva)
            .outerjoin(FluxoExame, FluxoExame.exame_id == Exame.id)
            .where(
                Exame.deleted_at.is_(None),
                Exame.etapa_atual.not_in([ETAPA_ESTORNADO, ETAPA_CANCELADO]),
            )
        )
    ).all()

    cont = {
        "congelacao": 0,
        "macroscopia": 0,
        "processamento": 0,
        "ihq": 0,
        "microscopia": 0,
        "arquivo": 0,
    }
    for tipo, etapa_exame, etapa in linhas:
        if etapa == ETAPA_ARQUIVO or etapa_exame == ETAPA_ARQUIVO:
            cont["arquivo"] += 1
        elif tipo == "CO" and etapa_exame == ETAPA_CONGELACAO:
            cont["congelacao"] += 1
        elif tipo == "IHQ" and etapa in ("RECEPCAO", ETAPA_IHQ):
            cont["ihq"] += 1
        elif etapa in ("AGUARDANDO_MICROSCOPIA", ETAPA_MICROSCOPIA):
            cont["microscopia"] += 1
        elif etapa in ("AGUARDANDO_PROCESSAMENTO", "PROCESSAMENTO"):
            cont["processamento"] += 1
        elif tipo in ("CG", "CCV") and etapa == "RECEPCAO":
            cont["processamento"] += 1
        elif tipo == "HP" and etapa in ("RECEPCAO", "MACROSCOPIA"):
            cont["macroscopia"] += 1

    return [
        {"key": "congelacao", "label": "Congelação", "count": cont["congelacao"], "route": "/filas/congelacao"},
        {"key": "macroscopia", "label": "Macroscopia", "count": cont["macroscopia"], "route": "/filas/macroscopia"},
        {"key": "processamento", "label": "Processamento", "count": cont["processamento"], "route": "/filas/processamento"},
        {"key": "ihq", "label": "IHQ", "count": cont["ihq"], "route": "/filas/ihq"},
        {"key": "microscopia", "label": "Microscopia", "count": cont["microscopia"], "route": "/filas/microscopia"},
        {"key": "arquivo", "label": "Arquivo", "count": cont["arquivo"], "route": "/filas/arquivo"},
    ]
