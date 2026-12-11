"""Regras do Painel da Coordenação (RF013/RF024): andamento por etapa, sem dados do paciente.

Somente leitura. As contagens partem das ocorrências em `ap_casos_etapa`:
- um caso está **ativo** numa etapa quando tem ocorrência PENDENTE ou EM_ANDAMENTO nela
  e não está devolvido, cancelado nem arquivado. Com a IHQ em paralelo ao HP (IHQ-D01),
  o mesmo caso pode estar ativo em duas etapas (ex.: Microscopia e IHQ): cada etapa o conta
  uma vez, e os totais contam casos distintos;
- a **entrada na etapa** é a conclusão da ocorrência linear anterior do caso (quando foi
  encaminhado); sem ela, o início registrado da ocorrência; sem este, a criação da linha.
  A ocorrência paralela de IHQ (`codigoInternoIhq` preenchido) entra pelo próprio início ou
  criação e não serve de referência para as etapas lineares;
- um caso **concluído** tem a Aprovação concluída na janela e status `LAUDO_CONCLUIDO`,
  `EM_ARQUIVAMENTO` ou `ARQUIVADO` (o Arquivo vem depois e não tira o caso da contagem);
- a linha da **Recepção** conta solicitações aguardando recebimento (só um COUNT em
  `ap_solicitacoes`), sem urgência, tempo nem prazo: esses dados exigiriam ler o payload
  da solicitação, que contém dados do paciente.
"""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from ..helpers.caso_etapa_helper import STATUS_ATIVOS
from ..providers.interfaces.painel_provider_interface import PainelProviderInterface

# Etapas sempre exibidas. Outras (Congelação, Triagem, IHQ...) aparecem só com casos ativos.
ETAPAS_PAINEL = ("RECEPCAO", "MACROSCOPIA", "PROCESSAMENTO", "MICROSCOPIA", "APROVACAO", "ARQUIVO")
# Ordem de exibição, igual a ETAPAS de frontend/src/constants/ap.ts; desconhecidas vão para o fim.
ORDEM_ETAPAS = (
    "RECEPCAO", "MACROSCOPIA", "CONGELACAO", "PROCESSAMENTO", "IHQ",
    "TRIAGEM_CITO", "MICROSCOPIA", "APROVACAO", "ARQUIVO", "EXTERNO",
)
ETAPA_SOLICITACOES = "RECEPCAO"

# Prazo padrão por etapa em horas, igual a PRAZO_ETAPA_HORAS do frontend (`prazo_padrao`).
# PROVISÓRIO até o SAP validar os prazos (RF022).
PRAZO_ETAPA_HORAS: dict[str, int] = {
    "RECEPCAO": 24, "MACROSCOPIA": 48, "CONGELACAO": 1, "PROCESSAMENTO": 48, "IHQ": 120,
    "TRIAGEM_CITO": 72, "MICROSCOPIA": 96, "APROVACAO": 48, "ARQUIVO": 72, "EXTERNO": 240,
}

STATUS_FORA_DO_ANDAMENTO = {"DEVOLVIDO", "CANCELADO", "ARQUIVADO"}
STATUS_CONCLUIDOS = {"LAUDO_CONCLUIDO", "EM_ARQUIVAMENTO", "ARQUIVADO"}
ETAPA_CONCLUSAO = "APROVACAO"
# Recife não tem horário de verão; "hoje" é o dia civil do hospital.
FUSO_HOSPITAL = timezone(timedelta(hours=-3))


def _data(valor: str | None) -> datetime | None:
    """Converte ISO 8601 (com `Z` ou offset) em datetime UTC; sem fuso, assume UTC."""
    if not valor:
        return None
    try:
        data = datetime.fromisoformat(valor)
    except ValueError:
        return None
    return data.replace(tzinfo=timezone.utc) if data.tzinfo is None else data.astimezone(timezone.utc)


def _paralela(ocorrencia: dict[str, Any]) -> bool:
    """Ocorrência de IHQ vinculada a um exame, que corre em paralelo ao fluxo linear do caso."""
    return bool(ocorrencia.get("codigoInternoIhq"))


def _entrada_na_etapa(ocorrencias: list[dict[str, Any]], indice: int) -> datetime | None:
    """Momento em que o caso entrou na etapa da ocorrência `indice` (lista ordenada por sequência)."""
    atual = ocorrencias[indice]
    if not _paralela(atual):
        for anterior in reversed(ocorrencias[:indice]):
            if _paralela(anterior):
                continue
            concluida = _data(anterior.get("concluidaEm"))
            if concluida:
                return concluida
    return _data(atual.get("iniciadaEm")) or _data(atual.get("criadoEm"))


def _ocorrencias_ativas(ocorrencias: list[dict[str, Any]]) -> list[int]:
    """Índices da ocorrência ativa mais recente de cada etapa do caso (IHQ paralela incluída)."""
    por_etapa: dict[str, int] = {}
    for indice, ocorrencia in enumerate(ocorrencias):
        if ocorrencia["status"] in STATUS_ATIVOS:
            por_etapa[ocorrencia["etapa"]] = indice
    return sorted(por_etapa.values())


def _data_conclusao(ocorrencias: list[dict[str, Any]]) -> datetime | None:
    """Conclusão mais recente da etapa de Aprovação."""
    datas = [
        _data(o.get("concluidaEm")) for o in ocorrencias
        if o["etapa"] == ETAPA_CONCLUSAO and o["status"] == "CONCLUIDA"
    ]
    datas = [data for data in datas if data]
    return max(datas) if datas else None


def _linha_vazia(etapa: str) -> dict[str, Any]:
    """Linha da etapa sem casos, com o prazo de referência."""
    return {
        "etapa": etapa, "contagem": "casos", "ativos": 0, "urgentes": 0, "acimaDoPrazo": 0,
        "prazoHoras": PRAZO_ETAPA_HORAS.get(etapa),
        "tempoMedioMinutos": None, "tempoMaximoMinutos": None,
    }


def _linha_solicitacoes(aguardando: int) -> dict[str, Any]:
    """Linha da Recepção: solicitações aguardando recebimento, sem urgência, tempo nem prazo."""
    return {
        "etapa": ETAPA_SOLICITACOES, "contagem": "solicitacoes", "ativos": aguardando, "urgentes": None,
        "acimaDoPrazo": 0, "prazoHoras": None, "tempoMedioMinutos": None, "tempoMaximoMinutos": None,
    }


def _posicao(etapa: str) -> int:
    """Posição da etapa na ordem de exibição; desconhecidas ficam no fim."""
    return ORDEM_ETAPAS.index(etapa) if etapa in ORDEM_ETAPAS else len(ORDEM_ETAPAS)


class PainelController:
    """Agrega o andamento dos casos para a coordenação, sem identificar pacientes."""

    def __init__(self, provider: PainelProviderInterface):
        """Recebe o provider de leitura do painel."""
        self.provider = provider

    async def resumo(self, agora: datetime | None = None) -> dict[str, Any]:
        """Monta os totais e a tabela por etapa. `agora` permite fixar o relógio nos testes."""
        agora = (agora or datetime.now(timezone.utc)).astimezone(timezone.utc)
        casos = await self.provider.listar_casos()
        por_caso: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for ocorrencia in await self.provider.listar_ocorrencias():
            por_caso[ocorrencia["casoNumero"]].append(ocorrencia)

        inicio_hoje = (
            agora.astimezone(FUSO_HOSPITAL).replace(hour=0, minute=0, second=0, microsecond=0)
        ).astimezone(timezone.utc)
        inicio_7_dias = inicio_hoje - timedelta(days=6)

        linhas = {etapa: _linha_vazia(etapa) for etapa in ETAPAS_PAINEL}
        linhas[ETAPA_SOLICITACOES] = _linha_solicitacoes(await self.provider.contar_solicitacoes_aguardando())
        tempos: dict[str, list[float]] = defaultdict(list)
        totais = {
            "ativos": 0, "urgentes": 0, "acimaDoPrazo": 0, "concluidosHoje": 0,
            "concluidos7Dias": 0, "cancelados": 0, "devolvidos": 0,
        }

        for caso in casos:
            status = caso["status"]
            ocorrencias = sorted(por_caso.get(caso["numeroInterno"], []), key=lambda o: o["sequencia"])
            if status == "CANCELADO":
                totais["cancelados"] += 1
            elif status == "DEVOLVIDO":
                totais["devolvidos"] += 1
            elif status in STATUS_CONCLUIDOS:
                concluido_em = _data_conclusao(ocorrencias)
                if concluido_em and inicio_hoje <= concluido_em <= agora:
                    totais["concluidosHoje"] += 1
                if concluido_em and inicio_7_dias <= concluido_em <= agora:
                    totais["concluidos7Dias"] += 1
            if status in STATUS_FORA_DO_ANDAMENTO:
                continue

            indices = _ocorrencias_ativas(ocorrencias)
            if not indices:
                continue
            # Totais por caso distinto, mesmo quando o caso está ativo em duas etapas.
            totais["ativos"] += 1
            if caso["urgente"]:
                totais["urgentes"] += 1
            acima_do_prazo = False
            for indice in indices:
                etapa = ocorrencias[indice]["etapa"]
                if etapa == ETAPA_SOLICITACOES:
                    # A linha da Recepção conta solicitações; o caso entra só nos totais (não ocorre hoje).
                    continue
                linha = linhas.setdefault(etapa, _linha_vazia(etapa))
                linha["ativos"] += 1
                if caso["urgente"]:
                    linha["urgentes"] += 1
                entrada = _entrada_na_etapa(ocorrencias, indice)
                if entrada is None:
                    continue
                minutos = max(0.0, (agora - entrada).total_seconds() / 60)
                tempos[etapa].append(minutos)
                prazo = PRAZO_ETAPA_HORAS.get(etapa)
                if prazo is not None and minutos > prazo * 60:
                    linha["acimaDoPrazo"] += 1
                    acima_do_prazo = True
            if acima_do_prazo:
                totais["acimaDoPrazo"] += 1

        for etapa, valores in tempos.items():
            linhas[etapa]["tempoMedioMinutos"] = round(sum(valores) / len(valores))
            linhas[etapa]["tempoMaximoMinutos"] = round(max(valores))

        etapas = sorted(linhas.values(), key=lambda linha: _posicao(linha["etapa"]))
        return {"geradoEm": agora.isoformat(), "totais": totais, "etapas": etapas}
