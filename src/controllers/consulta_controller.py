"""
Regras da Consulta e histórico (RF018, UC012).
==============================================
Tela só de consulta: nada é gravado. Busca o exame pelo nº interno (ou etiqueta interna), pelo
código de barras/nº da solicitação, pelo prontuário ou pelo nome do paciente (lido no AGHU) e
monta o resumo, a árvore frasco → blocos → lâminas e o histórico de movimentações.

A Recepção vê o estágio do laudo, nunca o texto de um laudo não liberado (única restrição de
visibilidade do MVP): o provider nem chega a devolver o texto.
"""
import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status

from ..helpers.etiqueta_helper import interpretar_codigo_lido, interpretar_etiqueta_interna
from ..providers.interfaces.consulta_provider_interface import ConsultaProviderInterface
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface

logger = logging.getLogger(__name__)

FUSO_HOSPITAL = ZoneInfo("America/Recife")
MINIMO_LETRAS_NOME = 3
LIMITE_RESULTADOS = 50
_SO_DIGITOS = re.compile(r"^\d{3,20}$")

ROTULOS_ETAPA = {
    "RECEPCAO": "Recepção",
    "CONGELACAO": "Congelação",
    "MACROSCOPIA": "Macroscopia",
    "AGUARDANDO_PROCESSAMENTO": "Aguardando Processamento",
    "PROCESSAMENTO": "Processamento",
    "AGUARDANDO_MICROSCOPIA": "Aguardando Microscopia",
    "MICROSCOPIA": "Microscopia",
    "IHQ": "IHQ",
    "LAUDO": "Laudo",
    "ARQUIVO": "Arquivo",
    "ESTORNADO": "Recebimento estornado",
    "CANCELADO": "Cancelado",
}

# Estágios do laudo mostrados à Recepção (UC012).
LAUDO_SEM = "SEM_LAUDO"
LAUDO_PRE = "PRE_LAUDO"
LAUDO_APROVADO = "APROVADO_AGUARDANDO_AGHU"
LAUDO_LIBERADO = "LIBERADO"
ROTULOS_LAUDO = {
    LAUDO_SEM: "Sem laudo",
    LAUDO_PRE: "Pré-laudo digitado",
    LAUDO_APROVADO: "Aguardando liberação no AGHU",
    LAUDO_LIBERADO: "Laudo liberado",
}

ROTULOS_ACAO_NC = {"DEVOLUCAO": "devolvido à origem", "ESTORNO": "recebimento estornado", "CANCELAMENTO": "exame cancelado"}

# Ação de auditoria → (evento, setor). Ações novas aparecem com o próprio nome.
EVENTOS_AUDITORIA = {
    "RECEBER_EXAME": ("Recebido", "Recepção"),
    "CONFIRMAR_CHEGADA_MACROSCOPIA": ("Chegada confirmada na Macroscopia", "Macroscopia"),
    "SALVAR_RASCUNHO_MACROSCOPIA": ("Rascunho da macroscopia salvo", "Macroscopia"),
    "CONCLUIR_MACROSCOPIA": ("Macroscopia concluída", "Macroscopia"),
    "CONFIRMAR_CHEGADA_PROCESSAMENTO": ("Chegada confirmada no Processamento", "Processamento"),
    "ENCAMINHAR_MICROSCOPIA": ("Encaminhado à Microscopia", "Processamento"),
    "ATUALIZAR_CONGELACAO": ("Congelação atualizada", "Congelação"),
    "MARCAR_LAUDO_AGHU": ("Marcação do laudo no AGHU", "Laudo"),
    "CONCLUIR_CONGELACAO": ("Congelação concluída", "Congelação"),
    "CONFIRMAR_CHEGADA_IHQ": ("Chegada confirmada na IHQ", "IHQ"),
    "ATUALIZAR_ROTINA_IHQ": ("Rotina técnica da IHQ atualizada", "IHQ"),
    "CONCLUIR_ROTINA_IHQ": ("Lâminas de IHQ prontas · enviado à Microscopia", "IHQ"),
    "CONFIRMAR_CHEGADA_MICROSCOPIA": ("Chegada confirmada na Microscopia", "Microscopia"),
    "SALVAR_LAUDO": ("Laudo salvo", "Microscopia"),
    "APROVAR_LAUDO": ("Laudo aprovado pelo patologista", "Microscopia"),
    "CONCLUIR_MICROSCOPIA": ("Microscopia concluída · enviado ao Arquivo", "Microscopia"),
    "CORRIGIR_MACROSCOPIA": ("Macroscopia retificada na Microscopia", "Microscopia"),
    "SOLICITAR_COMPLEMENTO": ("Complemento solicitado na Microscopia", "Microscopia"),
    "CONCLUIR_COMPLEMENTO": ("Complemento concluído", "Processamento"),
    "SALVAR_LAUDO_IHQ": ("Laudo de IHQ salvo", "Microscopia"),
    "APROVAR_LAUDO_IHQ": ("Laudo de IHQ aprovado", "Microscopia"),
    "CONCLUIR_LAUDO_IHQ": ("Laudo de IHQ concluído · enviado ao Arquivo", "Microscopia"),
    "SOLICITAR_NOVA_RODADA_IHQ": ("Nova rodada de IHQ solicitada", "Microscopia"),
}


def _agora() -> datetime:
    """Data e hora atuais em UTC. Isolada para os testes controlarem o relógio."""
    return datetime.now(timezone.utc)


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


def _dia_mes(momento: Optional[datetime]) -> str:
    """DD/MM no fuso do hospital."""
    momento = _utc(momento)
    return momento.astimezone(FUSO_HOSPITAL).strftime("%d/%m") if momento else ""


def _duracao(inicio: Optional[datetime], fim: datetime) -> Optional[str]:
    """Duração legível: minutos, horas ou dias."""
    inicio = _utc(inicio)
    if inicio is None:
        return None
    minutos = max(int((fim - inicio).total_seconds() // 60), 0)
    if minutos < 60:
        return f"{minutos} min"
    horas = minutos // 60
    if horas < 24:
        return f"{horas} h"
    dias = horas // 24
    return "1 dia" if dias == 1 else f"{dias} dias"


def _rotulo_etapa(etapa: Optional[str]) -> str:
    """Nome da etapa para a tela."""
    if not etapa:
        return "—"
    return ROTULOS_ETAPA.get(etapa, etapa.replace("_", " ").capitalize())


def _resumo_para_resposta(item: Dict[str, Any], nome_paciente: Optional[str] = None) -> Dict[str, Any]:
    """Linha da lista de resultados."""
    return {
        "exame_id": item["exame_id"],
        "numero_interno": item["numero_interno"],
        "tipo": item["tipo"],
        "codigo_solicitacao": item["codigo_solicitacao"],
        "prontuario": item["prontuario"],
        "nome_paciente": nome_paciente,
        "origem": item["origem"],
        "unidade": item["unidade"],
        "urgente": item["urgente"],
        "etapa_atual": item["etapa_atual"],
        "etapa_rotulo": _rotulo_etapa(item["etapa_atual"]),
        "recebido_em": _iso(item["recebido_em"]),
    }


async def _codigos_pelo_nome(
    nome: str,
    consulta_provider: ConsultaProviderInterface,
    solicitacao_provider: SolicitacaoProviderInterface,
) -> Dict[str, Optional[str]]:
    """Solicitações do AGHU cujo paciente contém o nome, com o nome de cada uma (só leitura)."""
    codigos_lab = await consulta_provider.listar_codigos_lab()
    if not codigos_lab:
        return {}
    pagina = await solicitacao_provider.listar_solicitacoes(
        pagina=1,
        por_pagina=LIMITE_RESULTADOS,
        codigos_status=None,
        codigos_lab=codigos_lab,
        consulta={"filtros": {"paciente": nome}},
    )
    return {item["codigo"]: item.get("nome_paciente") for item in pagina.get("solicitacoes", [])}


async def listar_recentes(consulta_provider: ConsultaProviderInterface) -> Dict[str, Any]:
    """Lista inicial da Consulta: os exames recebidos mais recentes, sem ler o AGHU."""
    recentes = await consulta_provider.listar_recentes(limite=LIMITE_RESULTADOS)
    exames = [_resumo_para_resposta(item) for item in recentes]
    return {"termo": "", "total": len(exames), "exames": exames}


async def buscar_exames(
    termo: str,
    consulta_provider: ConsultaProviderInterface,
    solicitacao_provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    """
    Busca pelos cinco identificadores (RF018): nº interno ou etiqueta interna, código de barras,
    nº da solicitação, prontuário ou nome. Todas as formas que casam são somadas.
    """
    texto = (termo or "").strip()
    if not texto:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Informe o que deseja buscar.")

    numeros: List[str] = []
    codigos: List[str] = []
    prontuarios: List[str] = []
    nomes: Dict[str, Optional[str]] = {}

    etiqueta = interpretar_etiqueta_interna(texto)
    if etiqueta:
        numeros.append(etiqueta[0])
    else:
        lido = interpretar_codigo_lido(texto)
        if lido:
            codigos.append(lido[0])
        if _SO_DIGITOS.match(texto):
            prontuarios.append(texto)
            codigos.append(texto)
        if not lido and not _SO_DIGITOS.match(texto):
            if sum(caractere.isalpha() for caractere in texto) < MINIMO_LETRAS_NOME:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Para buscar pelo nome, informe ao menos {MINIMO_LETRAS_NOME} letras.",
                )
            try:
                nomes = await _codigos_pelo_nome(texto, consulta_provider, solicitacao_provider)
            except HTTPException:
                raise
            except Exception as falha:  # AGHU fora do ar não derruba a consulta local.
                logger.error("Falha ao buscar pelo nome no AGHU: %s", falha)
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Não foi possível consultar o AGHU para buscar pelo nome. Tente pelo nº ou prontuário.",
                )
            codigos.extend(nomes.keys())

    encontrados = await consulta_provider.buscar_exames(
        numeros_internos=numeros,
        codigos_solicitacao=codigos,
        prontuarios=prontuarios,
        limite=LIMITE_RESULTADOS,
    )
    exames = [_resumo_para_resposta(item, nomes.get(item["codigo_solicitacao"])) for item in encontrados]
    return {"termo": texto, "total": len(exames), "exames": exames}


def _estagio_laudo(exame: Dict[str, Any]) -> str:
    """Estágio do laudo para consulta sem expor o texto antes da liberação."""
    congelacao = exame.get("congelacao")
    if congelacao is not None:
        if congelacao["laudo_copiado_aghu"]:
            return LAUDO_LIBERADO
        if congelacao["tem_laudo_texto"]:
            return LAUDO_PRE
        return LAUDO_SEM
    laudo = exame.get("laudo")
    if laudo is None:
        return LAUDO_SEM
    if exame.get("liberado_em") or laudo["laudo_copiado_aghu"]:
        return LAUDO_LIBERADO
    if laudo["situacao"] == "APROVADO":
        return LAUDO_APROVADO
    if laudo["tem_laudo_texto"]:
        return LAUDO_PRE
    return LAUDO_SEM


def _situacao(exame: Dict[str, Any], estagio_laudo: str) -> str:
    """Situação do exame em uma frase curta."""
    if any(nc["acao"] == "CANCELAMENTO" for nc in exame["nao_conformidades"]):
        return "Exame cancelado"
    if exame["etapa_atual"] == "ESTORNADO":
        return "Recebimento estornado · aguardando nova amostra"
    congelacao = exame.get("congelacao")
    if congelacao is not None and congelacao["concluido_em"] is not None:
        return "Concluído"
    if estagio_laudo != LAUDO_SEM:
        return ROTULOS_LAUDO[estagio_laudo]
    if exame["etapa_atual"] == "ARQUIVO":
        return "Concluído"
    return f"Em andamento · {_rotulo_etapa(exame['etapa_atual'])}"


def _texto_do_evento(acao: str, dados: Any, numero_interno: str) -> str:
    """Descrição do evento de auditoria para o histórico."""
    dados = dados if isinstance(dados, dict) else {}
    evento = EVENTOS_AUDITORIA.get(acao, (acao.replace("_", " ").capitalize(), None))[0]
    if acao == "RECEBER_EXAME":
        return f"{evento} · nº {numero_interno} · checklist completo"
    if acao == "CONCLUIR_MACROSCOPIA" and isinstance(dados.get("cassetes"), list):
        quantidade = len(dados["cassetes"])
        return f"{evento} · {quantidade} cassete{'s' if quantidade != 1 else ''}"
    if acao == "MARCAR_LAUDO_AGHU":
        return "Laudo registrado no AGHU" if dados.get("laudo_copiado_aghu", True) else "Marcação do laudo no AGHU desfeita"
    return evento


def _historico(exame: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Movimentações (auditoria) e não conformidades, da mais recente à mais antiga."""
    itens: List[Dict[str, Any]] = []
    for evento in exame["eventos"]:
        setor = EVENTOS_AUDITORIA.get(evento["acao"], (None, None))[1]
        itens.append(
            {
                "momento": _utc(evento["momento"]),
                "evento": _texto_do_evento(evento["acao"], evento["dados_novos"], exame["numero_interno"]),
                "responsavel": evento["usuario"],
                "setor": setor,
                "tipo": "MOVIMENTACAO",
            }
        )
    for nc in exame["nao_conformidades"]:
        motivo = nc["motivo"] or ""
        texto = f"Não conformidade · {motivo[:1].lower()}{motivo[1:]}"
        if nc["situacao"] == "AGUARDANDO_NOVA_AMOSTRA":
            texto += f" · {ROTULOS_ACAO_NC.get(nc['acao'], 'registrada')}"
        else:
            texto += f" · resolvida {_dia_mes(nc['resolvida_em'])}".rstrip()
        itens.append(
            {
                "momento": _utc(nc["registrado_em"]),
                "evento": texto,
                "responsavel": nc["registrado_por"],
                "setor": "Recepção",
                "tipo": "NAO_CONFORMIDADE",
            }
        )
    minimo = datetime.min.replace(tzinfo=timezone.utc)
    itens.sort(key=lambda item: item["momento"] or minimo, reverse=True)
    return [{**item, "momento": _iso(item["momento"])} for item in itens]


def _vinculos(exame: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Exames ligados a este: o de origem, os pedidos a partir dele e as referências externas."""
    vinculos: List[Dict[str, Any]] = []
    if exame["exame_origem"]:
        vinculos.append({**exame["exame_origem"], "relacao": "origem"})
    for derivado in exame["exames_derivados"]:
        vinculos.append({**derivado, "relacao": "pedido"})
    if exame["referencia_hp"]:
        vinculos.append({"exame_id": None, "numero_interno": exame["referencia_hp"], "tipo": "HP", "relacao": "referencia"})
    if exame["referencia_externa"]:
        vinculos.append({"exame_id": None, "numero_interno": exame["referencia_externa"], "tipo": None, "relacao": "externa"})
    return vinculos


async def obter_exame(
    exame_id: int,
    consulta_provider: ConsultaProviderInterface,
    solicitacao_provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    """Detalhe da consulta: resumo, árvore dos materiais, vínculos e histórico."""
    exame = await consulta_provider.obter_exame(exame_id)
    if exame is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exame não encontrado.")

    nome_paciente: Optional[str] = None
    try:  # Nome só lido no AGHU, nunca gravado. AGHU fora do ar não impede a consulta.
        solicitacao = await solicitacao_provider.obter_solicitacao_por_codigo(exame["codigo_solicitacao"])
        nome_paciente = solicitacao.get("nome_paciente") if solicitacao else None
    except Exception as falha:
        logger.warning("Nome do paciente indisponível no AGHU: %s", falha)

    agora = _agora()
    congelacao = exame.get("congelacao")
    fim = _utc(congelacao["concluido_em"]) if congelacao and congelacao["concluido_em"] else agora
    estagio = _estagio_laudo(exame)
    fluxo = exame.get("fluxo")
    laudo = exame.get("laudo")
    patologista = congelacao["patologista_id"] if congelacao else (laudo["patologista"] if laudo else None)

    return {
        **_resumo_para_resposta(exame, nome_paciente),
        "recebido_por": exame["recebido_por"],
        "externo": exame["externo"],
        "situacao": _situacao(exame, estagio),
        "estagio_laudo": estagio,
        "estagio_laudo_rotulo": ROTULOS_LAUDO[estagio],
        "tempo_total": _duracao(exame["recebido_em"], fim),
        "tempo_na_etapa": _duracao(fluxo["chegou_setor_em"] if fluxo else exame["recebido_em"], fim),
        "responsavel_etapa": fluxo["responsavel_usuario"] if fluxo else None,
        "patologista": patologista,
        "vinculos": _vinculos(exame),
        "amostras": exame["amostras"],
        "historico": _historico(exame),
    }
