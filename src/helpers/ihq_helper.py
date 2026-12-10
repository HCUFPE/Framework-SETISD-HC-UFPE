"""Máquina de estados, regras de precedência e validações puras de Imuno-histoquímica."""

from collections.abc import Collection, Mapping, Sequence
from typing import Any


STATUS_EXAME_IHQ = (
    "SOLICITADA",
    "EM_EXECUCAO_INTERNA",
    "AGUARDANDO_EXTERNO",
    "RESULTADO_RECEBIDO",
    "RETORNADA_MICROSCOPIA",
    "RESULTADO_REGISTRADO",
    "CANCELADA",
)

STATUS_EXAME_ENCERRADOS = (
    "CANCELADA",
    "RETORNADA_MICROSCOPIA",
    "RESULTADO_REGISTRADO",
)

STATUS_EXAME_ATIVOS_FILA = (
    "SOLICITADA",
    "EM_EXECUCAO_INTERNA",
    "AGUARDANDO_EXTERNO",
    "RESULTADO_RECEBIDO",
)

VIAS_EXECUCAO_RODADA = ("INTERNA", "EXTERNA")

STATUS_RODADA_IHQ = (
    "PLANEJADA",
    "EM_EXECUCAO",
    "AGUARDANDO_RESULTADO",
    "CONCLUIDA",
    "CANCELADA",
)

STATUS_RODADA_ABERTAS = (
    "PLANEJADA",
    "EM_EXECUCAO",
    "AGUARDANDO_RESULTADO",
)

DISPONIBILIDADES_VERIFICADAS = ("INTERNO", "EXTERNO")

STATUS_ANTICORPO_RODADA = (
    "SOLICITADO",
    "EXECUTADO",
    "PENDENTE",
    "CANCELADO",
)

STATUS_ANTICORPO_PENDENTES_CONCLUSAO = ("SOLICITADO", "PENDENTE")

TIPOS_BLOCO_IHQ = ("BLOCO", "CELL_BLOCK")


def _via_rodada(rodada: Mapping[str, Any]) -> str:
    """Lê `viaExecucao` ou `via_execucao` normalizado em caixa alta."""
    return str(rodada.get("viaExecucao") or rodada.get("via_execucao") or "").strip().upper()


def _rodada_tem_documento(
    rodada: Mapping[str, Any], rodadas_com_documento_ids: Collection[int]
) -> bool:
    """Indica se uma rodada externa já possui documento anexado ativo."""
    rodada_id = rodada.get("id")
    if rodada_id is not None and rodada_id in rodadas_com_documento_ids:
        return True
    return bool(
        rodada.get("possuiDocumento")
        or rodada.get("possui_documento")
        or rodada.get("documentos")
    )


def exame_imutavel(status_atual: str) -> bool:
    """Retorna True quando mutações diretas na bancada devem responder 409."""
    return status_atual in STATUS_EXAME_ENCERRADOS


def derivar_status_exame(
    status_atual: str,
    rodadas: Sequence[Mapping[str, Any]],
    *,
    chegada_registrada: bool | None = None,
    rodadas_com_documento_ids: Collection[int] = (),
) -> str:
    """Deriva o status consolidado de `ap_exames_ihq` conforme precedência de `design.md` (§5).

    Ordem de precedência:
    1. `CANCELADA`, `RETORNADA_MICROSCOPIA` ou `RESULTADO_REGISTRADO` -> preserva;
    2. Rodada externa em `AGUARDANDO_RESULTADO` -> `AGUARDANDO_EXTERNO`;
    3. Rodada em `EM_EXECUCAO`, ou `PLANEJADA` com chegada registrada (`EM_ANDAMENTO`) -> `EM_EXECUCAO_INTERNA`;
    4. Rodada `PLANEJADA` sem chegada registrada, ou nenhuma rodada ativa/concluída e exame não assumido -> `SOLICITADA`;
    5. Rodada externa `CONCLUIDA` com documento recebido e etapa técnica aberta -> `RESULTADO_RECEBIDO`;
    6. Exame assumido sem rodada aberta -> `EM_EXECUCAO_INTERNA`.
    """
    status_limpo = str(status_atual or "SOLICITADA").strip().upper() or "SOLICITADA"
    if status_limpo in STATUS_EXAME_ENCERRADOS:
        return status_limpo

    assumido = (
        status_limpo != "SOLICITADA"
        if chegada_registrada is None
        else bool(chegada_registrada)
    )
    rodadas_validas = [r for r in rodadas if r.get("status") != "CANCELADA"]

    if any(
        _via_rodada(r) == "EXTERNA" and r.get("status") == "AGUARDANDO_RESULTADO"
        for r in rodadas_validas
    ):
        return "AGUARDANDO_EXTERNO"

    if any(r.get("status") == "EM_EXECUCAO" for r in rodadas_validas) or (
        assumido and any(r.get("status") == "PLANEJADA" for r in rodadas_validas)
    ):
        return "EM_EXECUCAO_INTERNA"

    if any(r.get("status") == "PLANEJADA" for r in rodadas_validas) or (
        not rodadas_validas and not assumido
    ):
        return "SOLICITADA"

    if any(
        _via_rodada(r) == "EXTERNA"
        and r.get("status") == "CONCLUIDA"
        and _rodada_tem_documento(r, rodadas_com_documento_ids)
        for r in rodadas_validas
    ):
        return "RESULTADO_RECEBIDO"

    return "EM_EXECUCAO_INTERNA"


def resumo_anticorpos_rodadas(rodadas: Sequence[Mapping[str, Any]]) -> list[str]:
    """Extrai nomes distintos de anticorpos ativos nas rodadas não canceladas, em ordem cronológica."""
    nomes: list[str] = []
    vistos: set[str] = set()
    for rodada in rodadas:
        if rodada.get("status") == "CANCELADA":
            continue
        for item in rodada.get("anticorpos") or []:
            if item.get("removidoEm") or item.get("removido_em") or item.get("status") == "CANCELADO":
                continue
            nome = str(item.get("nome") or "").strip()
            if nome and nome not in vistos:
                vistos.add(nome)
                nomes.append(nome)
    return nomes
