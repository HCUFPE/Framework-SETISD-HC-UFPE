"""
Regras dos Indicadores e urgências (RF019, RF020, RF030).
=========================================================
- Alerta: cada Congelação ainda não recebida na Recepção (lida no AGHU), com o residente de
  plantão da escala do dia (RF020).
- Cards do mês: amostras em análise, liberados no prazo, fora do prazo e rejeitadas/canceladas.
- Painel de urgências: urgências ainda não liberadas, com etapa atual e tempo decorrido (RF030).
- Exames por etapa: exames em aberto agrupados pela etapa atual.

Os prazos vêm de `src/config.py` (provisórios até a definição do SLA por fase). Nada é gravado.
"""
import logging
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from ..config import settings
from ..controllers import recebimento_controller
from ..providers.interfaces.indicadores_provider_interface import IndicadoresProviderInterface
from ..providers.interfaces.recebimento_provider_interface import RecebimentoProviderInterface
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface

logger = logging.getLogger(__name__)

FUSO_HOSPITAL = ZoneInfo("America/Recife")
MESES = [
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
]
NOMES_DOS_TIPOS = {"CO": "Congelação", "HP": "HP", "IHQ": "IHQ", "CG": "CG", "CCV": "CCV"}

ROTULOS_ETAPA = {
    "RECEPCAO": "Recepção",
    "CONGELACAO": "Congelação",
    "MACROSCOPIA": "Macroscopia",
    "AGUARDANDO_PROCESSAMENTO": "Aguardando Processamento",
    "PROCESSAMENTO": "Processamento",
    "AGUARDANDO_MICROSCOPIA": "Aguardando Microscopia",
    "MICROSCOPIA": "Microscopia",
    "IHQ": "IHQ",
}

# Tempo na etapa atual a partir do qual a urgência aparece em vermelho (minutos).
# Provisório, como os prazos: a especificação ainda não fixou o SLA por fase.
LIMITE_CRITICO_MINUTOS = {
    "RECEPCAO": 10,
    "CONGELACAO": 60,
    "MACROSCOPIA": 180,
    "AGUARDANDO_PROCESSAMENTO": 24 * 60,
    "PROCESSAMENTO": 48 * 60,
    "AGUARDANDO_MICROSCOPIA": 24 * 60,
    "MICROSCOPIA": 48 * 60,
    "IHQ": 48 * 60,
}

# Grupos do quadro "Exames por etapa", na ordem do protótipo. `sempre` = mostra mesmo zerado.
GRUPOS_ETAPA: List[Tuple[str, str, bool]] = [
    ("RECEPCAO", "Recepção", True),
    ("CONGELACAO", "Congelação", False),
    ("MACROSCOPIA", "Macroscopia", True),
    ("PROCESSAMENTO", "Processamento", True),
    ("IHQ", "IHQ", False),
    ("MICROSCOPIA", "Microscopia", True),
    ("AGUARDANDO_COMPLEMENTO", "Aguardando complemento", True),
    ("AGUARDANDO_LIBERACAO_AGHU", "Aguardando liberação AGHU", True),
]
GRUPO_DA_ETAPA = {
    "AGUARDANDO_PROCESSAMENTO": "PROCESSAMENTO",
    "AGUARDANDO_MICROSCOPIA": "MICROSCOPIA",
}


def _agora() -> datetime:
    """Momento atual em UTC. Isolada para os testes controlarem o relógio."""
    return datetime.now(timezone.utc)


def _utc(momento: Optional[datetime]) -> Optional[datetime]:
    """Garante o fuso UTC (o SQLite devolve as datas sem fuso, sempre em UTC)."""
    if momento is None:
        return None
    if momento.tzinfo is None:
        return momento.replace(tzinfo=timezone.utc)
    return momento.astimezone(timezone.utc)


def _sem_fuso(momento: datetime) -> datetime:
    """UTC sem fuso, para comparar com o banco."""
    return momento.astimezone(timezone.utc).replace(tzinfo=None)


def _duracao(minutos: int) -> str:
    """Tempo decorrido como no protótipo: 12 min, 4h10, 1 dia."""
    minutos = max(minutos, 0)
    if minutos < 60:
        return f"{minutos} min"
    if minutos < 24 * 60:
        return f"{minutos // 60}h{minutos % 60:02d}"
    dias = minutos // (24 * 60)
    return "1 dia" if dias == 1 else f"{dias} dias"


def _minutos(inicio: Optional[datetime], fim: datetime) -> int:
    """Minutos entre os dois momentos."""
    inicio = _utc(inicio)
    return int((fim - inicio).total_seconds() // 60) if inicio else 0


def _mes(referencia: date) -> Tuple[datetime, datetime]:
    """Primeiro instante do mês e do mês seguinte, no fuso do hospital, em UTC sem fuso."""
    inicio = referencia.replace(day=1)
    seguinte = (inicio + timedelta(days=32)).replace(day=1)

    def limite(dia: date) -> datetime:
        return _sem_fuso(datetime.combine(dia, time.min, FUSO_HOSPITAL))

    return limite(inicio), limite(seguinte)


def _no_prazo(item: Dict[str, Any]) -> bool:
    """Liberado dentro do prazo do tipo (CO em horas, os demais em dias)."""
    prazo = (
        timedelta(hours=settings.PRAZO_CONGELACAO_HORAS)
        if item["tipo"] == "CO"
        else timedelta(days=settings.PRAZO_LAUDO_DIAS)
    )
    recebido, liberado = _utc(item["recebido_em"]), _utc(item["liberado_em"])
    return bool(recebido and liberado and liberado - recebido <= prazo)


async def _congelacoes_pendentes(
    solicitacao_provider: SolicitacaoProviderInterface,
    recebimento_provider: RecebimentoProviderInterface,
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Solicitações com Congelação ainda não recebida (AGHU). AGHU fora do ar não derruba a tela."""
    try:
        pagina = await recebimento_controller.listar_solicitacoes(
            1, 20, True, solicitacao_provider, recebimento_provider, filtros={"bancada": "CO"}
        )
    except Exception as falha:
        logger.warning("Congelações pendentes indisponíveis: %s", falha)
        return [], "Não foi possível consultar o AGHU para as novas congelações."
    pendentes = [
        item
        for item in pagina["solicitacoes"]
        if "CO" in item["bancadas"] and not any(numero.startswith("CO-") for numero in item["numeros_internos"])
    ]
    return pendentes, None


def _tipo_rotulo(exame: Dict[str, Any]) -> str:
    """Tipo exibido no painel; HP que veio de CO aparece como 'HP (de CO)'."""
    rotulo = NOMES_DOS_TIPOS.get(exame["tipo"], exame["tipo"])
    if exame.get("tipo_origem"):
        rotulo = f"{rotulo} (de {exame['tipo_origem']})"
    return rotulo


def _etapa_rotulo(exame: Dict[str, Any]) -> str:
    """Etapa exibida no painel."""
    if exame["tipo"] == "CO" and exame["co_tem_laudo"]:
        return "Laudo · aguardando liberação no AGHU"
    return ROTULOS_ETAPA.get(exame["etapa"], exame["etapa"].replace("_", " ").capitalize())


def _grupo(exame: Dict[str, Any]) -> str:
    """Grupo do quadro "Exames por etapa"."""
    if exame["tipo"] == "CO" and exame["co_tem_laudo"]:
        return "AGUARDANDO_LIBERACAO_AGHU"
    return GRUPO_DA_ETAPA.get(exame["etapa"], exame["etapa"])


async def obter_painel(
    provider: IndicadoresProviderInterface,
    solicitacao_provider: SolicitacaoProviderInterface,
    recebimento_provider: RecebimentoProviderInterface,
) -> Dict[str, Any]:
    """Tudo o que a tela de Indicadores e urgências mostra."""
    agora = _agora()
    hoje = agora.astimezone(FUSO_HOSPITAL).date()
    inicio_mes, fim_mes = _mes(hoje)
    nome_mes = MESES[hoje.month - 1]

    # --- Alertas de nova congelação (RF020) ---
    pendentes, aviso_aghu = await _congelacoes_pendentes(solicitacao_provider, recebimento_provider)
    plantao = await provider.residente_de_plantao(hoje)
    alertas = [
        {
            "codigo_solicitacao": item["codigo"],
            "origem": item["unidade"] or item["origem"],
            "residente_plantao": plantao["nome"] if plantao else None,
        }
        for item in pendentes
    ]

    # --- Cards (RF019) ---
    em_aberto = await provider.listar_exames_em_aberto()
    liberados = await provider.listar_liberados(inicio_mes, fim_mes)
    no_prazo = sum(1 for item in liberados if _no_prazo(item))
    nao_conformidades = await provider.contar_nao_conformidades(inicio_mes, fim_mes)
    # Rejeitadas: devolvidas antes do recebimento e estornadas depois; canceladas: UC010.
    rejeitadas = sum(nao_conformidades.get(acao, 0) for acao in ("DEVOLUCAO", "ESTORNO", "CANCELAMENTO"))

    cards = {
        "amostras_em_analise": {"valor": len(em_aberto), "detalhe": "em todas as etapas"},
        "liberados_no_prazo": {
            "valor": round(100 * no_prazo / len(liberados)) if liberados else None,
            "detalhe": f"{nome_mes} · {no_prazo} de {len(liberados)}",
        },
        "fora_do_prazo": {"valor": len(liberados) - no_prazo, "detalhe": nome_mes},
        "rejeitadas_ou_canceladas": {
            "valor": rejeitadas,
            "detalhe": f"{nome_mes} · {nao_conformidades['total']} não conformidade"
            + ("s" if nao_conformidades["total"] != 1 else ""),
        },
    }

    # --- Painel de urgências (RF030) ---
    urgencias: List[Dict[str, Any]] = []
    for item in pendentes:
        dia = date.fromisoformat(item["data_solicitacao"]) if item.get("data_solicitacao") else hoje
        desde = datetime.combine(dia, time.min, FUSO_HOSPITAL).astimezone(timezone.utc)
        minutos = _minutos(desde, agora)
        urgencias.append(
            {
                "exame_id": None,
                "numero": item["codigo"],
                "tipo": "Congelação",
                "etapa": "Recepção · aguardando",
                "tempo_decorrido": "hoje" if dia == hoje else _duracao(minutos),
                "minutos": minutos,
                "critico": True,  # Congelação esperando a Recepção é sempre crítica.
            }
        )
    for exame in em_aberto:
        if not exame["urgente"]:
            continue
        minutos_na_etapa = _minutos(exame["chegou_etapa_em"], agora)
        limite = LIMITE_CRITICO_MINUTOS.get(exame["etapa"])
        critico = (
            limite is not None
            and not (exame["tipo"] == "CO" and exame["co_tem_laudo"])
            and minutos_na_etapa > limite
        )
        minutos_total = _minutos(exame["recebido_em"], agora)
        urgencias.append(
            {
                "exame_id": exame["exame_id"],
                "numero": exame["numero_interno"],
                "tipo": _tipo_rotulo(exame),
                "etapa": _etapa_rotulo(exame),
                "tempo_decorrido": _duracao(minutos_total),
                "minutos": minutos_total,
                "critico": critico,
            }
        )
    urgencias.sort(key=lambda item: (not item["critico"], -item["minutos"]))

    # --- Exames por etapa ---
    contagem: Dict[str, int] = {}
    for exame in em_aberto:
        grupo = _grupo(exame)
        contagem[grupo] = contagem.get(grupo, 0) + 1
    por_etapa = [
        {"etapa": chave, "rotulo": rotulo, "quantidade": contagem.get(chave, 0)}
        for chave, rotulo, sempre in GRUPOS_ETAPA
        if sempre or contagem.get(chave, 0)
    ]

    return {
        "mes": nome_mes,
        "alertas": alertas,
        "aviso_aghu": aviso_aghu,
        "cards": cards,
        "urgencias": urgencias,
        "exames_por_etapa": por_etapa,
    }
