"""Regras puras sobre as ocorrências de etapa do caso, sem acesso a banco."""

from typing import Any


STATUS_ATIVOS = ("PENDENTE", "EM_ANDAMENTO")
STATUS_EM_ANDAMENTO_CASO = {"AGUARDANDO_APROVACAO", "IHQ_AGUARDANDO_EXTERNO"}
STATUS_CASO_INTERROMPIDO = ("DEVOLVIDO", "CANCELADO")
OBSERVACAO_INTERROMPIDA = "Etapa interrompida: o caso estava {status} quando as ocorrências foram registradas."

# Observações padronizadas das ocorrências interrompidas ou reabertas por retorno
# (add-macroscopy-return-flow). Formato "CODIGO: texto livre"; o código separa nos
# indicadores o retorno por erro do retorno técnico (pedido do Barioni em 11/11).
RETORNOS = {
    "DEVOLVIDA_RECEPCAO": ("ERRO", "Devolvido à Recepção"),
    "EXAME_CANCELADO": ("ERRO", "Exame cancelado"),
    "RETORNO_DEVOLUCAO": ("ERRO", "Regularizado após devolução"),
    "REVISAO_PECA": ("TECNICO", "Revisão da peça"),
    "RETORNO_MACROSCOPIA": ("TECNICO", "Retornado à Macroscopia"),
}


def observacao_retorno(codigo: str, texto: str | None = None) -> str:
    """`REVISAO_PECA: margem não avaliável`; o código precisa estar em `RETORNOS`."""
    if codigo not in RETORNOS:
        raise ValueError(f"Código de retorno desconhecido: {codigo}")
    return f"{codigo}: {texto.strip()}" if texto and texto.strip() else codigo


def ler_retorno(observacao: str | None) -> dict[str, str] | None:
    """Converte a observação padronizada em `{codigo, tipo, rotulo, motivo}`; None se não for retorno."""
    if not observacao:
        return None
    codigo, _, motivo = observacao.partition(":")
    if codigo not in RETORNOS:
        return None
    tipo, rotulo = RETORNOS[codigo]
    return {"codigo": codigo, "tipo": tipo, "rotulo": rotulo, "motivo": motivo.strip() or None}


def etapas_inferidas(payload: dict[str, Any], status_caso: str) -> list[dict[str, Any]]:
    """Reconstrói as ocorrências de um caso antigo a partir de `etapaAtual` e do status.

    Usado quando o payload não traz o array `etapas`.
    """
    entrada = payload.get("dataEntradaSap")
    responsavel = payload.get("responsavelEntrada")
    etapas: list[dict[str, Any]] = [{
        "etapa": "RECEPCAO", "sequencia": 1, "status": "CONCLUIDA",
        "iniciadaEm": entrada, "concluidaEm": entrada,
        "responsavelInicio": responsavel, "responsavelFim": responsavel,
    }]
    etapa_atual = payload.get("etapaAtual")
    if etapa_atual and etapa_atual != "RECEPCAO":
        em_andamento = status_caso.startswith("EM_") or status_caso in STATUS_EM_ANDAMENTO_CASO
        etapas.append({
            "etapa": etapa_atual,
            "sequencia": 2,
            "status": "EM_ANDAMENTO" if em_andamento else "PENDENTE",
            "iniciadaEm": payload.get("etapaAtualDesde") if em_andamento else None,
        })
    return etapas


def etapas_para_backfill(payload: dict[str, Any], status_caso: str) -> list[dict[str, Any]]:
    """Ocorrências a registrar para um caso existente (migração, carga demo e startup).

    Parte do array `etapas` do payload ou, sem ele, de `etapaAtual`. Caso DEVOLVIDO ou
    CANCELADO não fica com ocorrência ativa: a ocorrência ativa vira `DISPENSADA` com
    observação padronizada, preservando em que etapa o caso parou sem levá-lo a uma fila.
    """
    etapas = [dict(etapa) for etapa in (payload.get("etapas") or etapas_inferidas(payload, status_caso))]
    if status_caso in STATUS_CASO_INTERROMPIDO:
        for etapa in etapas:
            if etapa["status"] in STATUS_ATIVOS:
                etapa["status"] = "DISPENSADA"
                etapa["concluidaEm"] = etapa.get("concluidaEm") or payload.get("etapaAtualDesde")
                etapa["observacao"] = OBSERVACAO_INTERROMPIDA.format(status=status_caso)
    return etapas
