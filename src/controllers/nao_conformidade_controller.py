"""
Regras da relação de rejeitadas e não conformidades (RF011, RF019, UC013).
==========================================================================
Substitui a aba de rejeição da planilha: lista por período, com a situação atual, os cards de
resumo e a exportação em CSV. Só leitura: as não conformidades são registradas no Recebimento.

Amostra recebida depois sai dos pendentes, mas continua na relação e nos totais (UC013).
"""
import csv
import io
import logging
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status

from ..models.exame import (
    ACAO_CANCELAMENTO,
    ACAO_DEVOLUCAO,
    ACAO_ESTORNO,
    SITUACAO_NC_AGUARDANDO,
    SITUACAO_NC_NOVA_SOLICITACAO,
    SITUACAO_NC_RECEBIDA_DEPOIS,
)
from ..providers.interfaces.nao_conformidade_provider_interface import NaoConformidadeProviderInterface
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface

logger = logging.getLogger(__name__)

FUSO_HOSPITAL = ZoneInfo("America/Recife")
DIAS_PADRAO = 7
MAXIMO_DIAS = 366

FILTRO_PENDENTE = "PENDENTE"
FILTRO_RESOLVIDA = "RESOLVIDA"
SITUACOES_DO_FILTRO = {
    FILTRO_PENDENTE: [SITUACAO_NC_AGUARDANDO],
    FILTRO_RESOLVIDA: [SITUACAO_NC_RECEBIDA_DEPOIS, SITUACAO_NC_NOVA_SOLICITACAO],
}
ROTULOS_ACAO = {
    ACAO_DEVOLUCAO: "Devolvido",
    ACAO_ESTORNO: "Estornado",
    ACAO_CANCELAMENTO: "Cancelado",
}
ROTULO_SEM_SOLICITACAO = "Registrado"

COLUNAS_CSV = [
    "Data",
    "Solicitação",
    "Exame",
    "Nº interno",
    "Prontuário",
    "Material sem solicitação",
    "Motivo",
    "Detalhamento",
    "Origem",
    "Ação",
    "Situação",
    "Registrado por",
]


def _hoje() -> date:
    """Dia atual no fuso do hospital. Isolada para os testes controlarem o relógio."""
    return datetime.now(FUSO_HOSPITAL).date()


def _utc(momento: Optional[datetime]) -> Optional[datetime]:
    """Garante o fuso UTC. O SQLite devolve as datas sem fuso, sempre em UTC."""
    if momento is None:
        return None
    if momento.tzinfo is None:
        return momento.replace(tzinfo=timezone.utc)
    return momento.astimezone(timezone.utc)


def _iso(momento: Optional[datetime]) -> Optional[str]:
    """Formata o momento em ISO 8601 UTC."""
    momento = _utc(momento)
    return momento.strftime("%Y-%m-%dT%H:%M:%SZ") if momento else None


def _local(momento: Optional[datetime], formato: str) -> str:
    """Formata o momento no fuso do hospital."""
    momento = _utc(momento)
    return momento.astimezone(FUSO_HOSPITAL).strftime(formato) if momento else ""


def _periodo(de: Optional[date], ate: Optional[date]) -> Tuple[date, date, datetime, datetime]:
    """Valida o período (dias do hospital) e devolve os limites em UTC sem fuso: [inicio, fim)."""
    ate = ate or _hoje()
    de = de or ate - timedelta(days=DIAS_PADRAO)
    if de > ate:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A data inicial não pode ser depois da data final.",
        )
    if (ate - de).days > MAXIMO_DIAS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"O período pode ter no máximo {MAXIMO_DIAS} dias.",
        )

    def limite(dia: date) -> datetime:
        """Meia-noite do dia no hospital, convertida para UTC sem fuso."""
        return datetime.combine(dia, time.min, FUSO_HOSPITAL).astimezone(timezone.utc).replace(tzinfo=None)

    return de, ate, limite(de), limite(ate + timedelta(days=1))


def _rotulo_situacao(item: Dict[str, Any]) -> str:
    """Situação para a tela e o CSV (UC013)."""
    if item["situacao"] == SITUACAO_NC_AGUARDANDO:
        return "Pendente"
    dia = _local(item["resolvida_em"], "%d/%m")
    if item["acao"] == ACAO_CANCELAMENTO:
        return f"Encerrada {dia}".strip()  # Exame cancelado: não há amostra a esperar (UC010).
    if item["situacao"] == SITUACAO_NC_NOVA_SOLICITACAO:
        return f"Nova solicitação {dia}".strip()
    return f"Resolvida {dia}".strip()


def _origem_texto(origem: Optional[str], unidade: Optional[str]) -> Optional[str]:
    """Origem · unidade, como na lista da Recepção."""
    partes = [parte for parte in (origem, unidade) if parte]
    return " · ".join(partes) or None


async def _dados_do_aghu(
    codigos: List[str], solicitacao_provider: SolicitacaoProviderInterface
) -> Dict[str, Dict[str, Any]]:
    """Origem, unidade e prontuário das solicitações ainda sem exame (só leitura, uma vez cada)."""
    dados: Dict[str, Dict[str, Any]] = {}
    for codigo in codigos:
        try:
            solicitacao = await solicitacao_provider.obter_solicitacao_por_codigo(codigo)
        except Exception as falha:  # AGHU fora do ar não impede a relação.
            logger.warning("Solicitação %s indisponível no AGHU: %s", codigo, falha)
            continue
        if solicitacao:
            dados[codigo] = solicitacao
    return dados


def _para_resposta(item: Dict[str, Any], aghu: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Linha da relação, com origem e prontuário do exame ou, antes do recebimento, do AGHU."""
    solicitacao = aghu.get(item["codigo_solicitacao"] or "", {})
    origem = _origem_texto(
        item["origem"] or solicitacao.get("origem"),
        item["unidade"] or solicitacao.get("unidade"),
    )
    sem_solicitacao = item["codigo_solicitacao"] is None
    return {
        "id": item["id"],
        "registrado_em": _iso(item["registrado_em"]),
        "codigo_solicitacao": item["codigo_solicitacao"],
        "tipo_exame": item["tipo_exame"],
        "numero_interno": item["numero_interno"],
        "exame_id": item["exame_id"],
        "prontuario": item["prontuario"] or solicitacao.get("prontuario"),
        "identificacao_material": item["identificacao_material"],
        "motivo_id": item["motivo_id"],
        "motivo": item["motivo"],
        "detalhamento": item["detalhamento"],
        "origem": origem,
        "acao": item["acao"],
        "acao_rotulo": ROTULO_SEM_SOLICITACAO if sem_solicitacao else ROTULOS_ACAO.get(item["acao"], item["acao"]),
        "situacao": item["situacao"],
        "situacao_rotulo": _rotulo_situacao(item),
        "pendente": item["situacao"] == SITUACAO_NC_AGUARDANDO,
        "resolvida_em": _iso(item["resolvida_em"]),
        "registrado_por": item["registrado_por"],
    }


async def listar(
    de: Optional[date],
    ate: Optional[date],
    motivo_id: Optional[int],
    origem: Optional[str],
    situacao: Optional[str],
    provider: NaoConformidadeProviderInterface,
    solicitacao_provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    """Relação do período com os filtros, os cards de resumo e as origens para o filtro."""
    de, ate, inicio, fim = _periodo(de, ate)
    situacoes = SITUACOES_DO_FILTRO.get(situacao) if situacao else None
    registros = await provider.listar_por_periodo(inicio, fim, motivo_id, situacoes)

    sem_exame = sorted({r["codigo_solicitacao"] for r in registros if r["codigo_solicitacao"] and r["exame_id"] is None})
    aghu = await _dados_do_aghu(sem_exame, solicitacao_provider)
    linhas = [_para_resposta(registro, aghu) for registro in registros]

    origens = sorted({linha["origem"] for linha in linhas if linha["origem"]})
    if origem:
        linhas = [linha for linha in linhas if linha["origem"] == origem]

    contagem = Counter(linha["motivo"] for linha in linhas)
    mais_frequente = None
    if contagem:
        # Empate: o motivo que aparece primeiro em ordem alfabética, para o card não oscilar.
        motivo, quantidade = sorted(contagem.items(), key=lambda par: (-par[1], par[0]))[0]
        mais_frequente = {"motivo": motivo, "quantidade": quantidade}

    return {
        "de": de.isoformat(),
        "ate": ate.isoformat(),
        "resumo": {
            "total": len(linhas),
            "motivo_mais_frequente": mais_frequente,
            "pendentes": sum(1 for linha in linhas if linha["pendente"]),
        },
        "origens": origens,
        "nao_conformidades": linhas,
    }


def _celula(valor: Any) -> str:
    """Texto seguro para planilha: evita que o Excel interprete o conteúdo como fórmula."""
    texto = "" if valor is None else str(valor)
    if texto[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{texto}"
    return texto


async def exportar_csv(
    de: Optional[date],
    ate: Optional[date],
    motivo_id: Optional[int],
    origem: Optional[str],
    situacao: Optional[str],
    provider: NaoConformidadeProviderInterface,
    solicitacao_provider: SolicitacaoProviderInterface,
) -> Tuple[str, str]:
    """Relação filtrada em CSV (separador `;`, com BOM para o Excel) e o nome do arquivo."""
    relacao = await listar(de, ate, motivo_id, origem, situacao, provider, solicitacao_provider)
    saida = io.StringIO()
    escritor = csv.writer(saida, delimiter=";", lineterminator="\r\n")
    escritor.writerow(COLUNAS_CSV)
    for linha in relacao["nao_conformidades"]:
        momento = datetime.strptime(linha["registrado_em"], "%Y-%m-%dT%H:%M:%SZ") if linha["registrado_em"] else None
        escritor.writerow(
            [
                _celula(value)
                for value in (
                    _local(momento, "%d/%m/%Y %H:%M"),
                    linha["codigo_solicitacao"] or "Sem solicitação",
                    linha["tipo_exame"],
                    linha["numero_interno"],
                    linha["prontuario"],
                    linha["identificacao_material"],
                    linha["motivo"],
                    linha["detalhamento"],
                    linha["origem"],
                    linha["acao_rotulo"],
                    linha["situacao_rotulo"],
                    linha["registrado_por"],
                )
            ]
        )
    nome = f"nao_conformidades_{relacao['de']}_a_{relacao['ate']}.csv"
    return "﻿" + saida.getvalue(), nome
