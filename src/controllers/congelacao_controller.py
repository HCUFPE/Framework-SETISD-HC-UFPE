"""
Regras da Congelação (RF020, RF024, UC014).

O CO tem fila própria, separada da Microscopia, e não passa por Macroscopia nem Processamento.
A tela segue a aba "Congela" da planilha: dados do AGHU só para leitura (nº interno, solicitação,
paciente, registro, sexo, material e data) e, no sistema, residente, patologista, quantidade de
lâminas e o laudo em texto livre. O laudo é copiado pelo usuário para o AGHU; o sistema não escreve
no AGHU e só guarda a marcação "laudo registrado no AGHU".
"""
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..helpers.audit_helper import registrar_auditoria
from ..models.exame import ETAPA_ARQUIVO, ETAPA_CONGELACAO
from ..providers.interfaces.congelacao_provider_interface import CongelacaoProviderInterface
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface

logger = logging.getLogger("congelacao")

CATEGORIA_AUDITORIA = "NEGOCIO_CLINICO"
CAMPOS_EDITAVEIS = ("residente_id", "patologista_id", "qtde_laminas", "laudo_texto")
# Etapas exibidas na tela do CO (RF024): Recepção → Congelação → Laudo → Copiado para o AGHU.
ROTULOS_DAS_ETAPAS = (
    ("RECEPCAO", "Recepção"),
    ("CONGELACAO", "Congelação"),
    ("LAUDO", "Laudo"),
    ("COPIADO_AGHU", "Copiado para o AGHU"),
)


def _erro(codigo_http: int, detalhe: str) -> HTTPException:
    """Cria a HTTPException no formato padrão `{"detail": ...}`."""
    return HTTPException(status_code=codigo_http, detail=detalhe)


def _agora() -> datetime:
    """Retorna a data e a hora atuais em UTC. Isolada para os testes controlarem o relógio."""
    return datetime.now(timezone.utc)


def _formatar_momento(momento: Optional[datetime]) -> Optional[str]:
    """Formata o momento em ISO 8601 UTC. O SQLite devolve datas sem fuso, sempre em UTC."""
    if momento is None:
        return None
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    return momento.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _texto_ou_nulo(valor: Optional[str]) -> Optional[str]:
    """Remove os espaços das bordas e converte o vazio em None."""
    if valor is None:
        return None
    return valor.strip() or None


def _etapas(congelacao: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Situação de cada etapa exibida na tela do CO."""
    feitas = {
        "RECEPCAO": True,
        "CONGELACAO": bool(
            congelacao["residente_id"] and congelacao["patologista_id"] and congelacao["qtde_laminas"]
        ),
        "LAUDO": bool(congelacao["laudo_texto"]),
        "COPIADO_AGHU": congelacao["laudo_copiado_aghu"],
    }
    return [{"etapa": etapa, "rotulo": rotulo, "feita": feitas[etapa]} for etapa, rotulo in ROTULOS_DAS_ETAPAS]


def _faltando_para_concluir(congelacao: Dict[str, Any]) -> List[str]:
    """O que ainda falta para concluir a congelação."""
    faltando = []
    if not congelacao["residente_id"]:
        faltando.append("residente")
    if not congelacao["patologista_id"]:
        faltando.append("patologista responsável")
    if not congelacao["qtde_laminas"]:
        faltando.append("quantidade de lâminas")
    if not congelacao["laudo_texto"]:
        faltando.append("laudo")
    if not congelacao["laudo_copiado_aghu"]:
        faltando.append("marcação de laudo registrado no AGHU")
    return faltando


def _para_resposta(congelacao: Dict[str, Any]) -> Dict[str, Any]:
    """Formata a congelação para a API, com as etapas e o que falta para concluir."""
    resposta = {
        **{chave: valor for chave, valor in congelacao.items() if chave != "amostras"},
        "recebido_em": _formatar_momento(congelacao["recebido_em"]),
        "laudo_copiado_em": _formatar_momento(congelacao["laudo_copiado_em"]),
        "concluido_em": _formatar_momento(congelacao["concluido_em"]),
        "concluida": congelacao["concluido_em"] is not None,
        "etapas": _etapas(congelacao),
        "faltando_para_concluir": _faltando_para_concluir(congelacao),
    }
    if "amostras" in congelacao:
        resposta["amostras"] = congelacao["amostras"]
    return resposta


def _estado_auditado(congelacao: Dict[str, Any]) -> Dict[str, Any]:
    """Campos gravados na auditoria, antes e depois de cada mudança."""
    return {
        "etapa_atual": congelacao["etapa_atual"],
        "residente_id": congelacao["residente_id"],
        "patologista_id": congelacao["patologista_id"],
        "qtde_laminas": congelacao["qtde_laminas"],
        "laudo_texto": congelacao["laudo_texto"],
        "laudo_copiado_aghu": congelacao["laudo_copiado_aghu"],
        "laudo_copiado_por": congelacao["laudo_copiado_por"],
        "laudo_copiado_em": _formatar_momento(congelacao["laudo_copiado_em"]),
        "concluido_em": _formatar_momento(congelacao["concluido_em"]),
    }


async def _exigir_congelacao(exame_id: int, provider: CongelacaoProviderInterface) -> Dict[str, Any]:
    """Retorna a congelação do exame CO ou responde 404."""
    congelacao = await provider.obter(exame_id)
    if congelacao is None:
        raise _erro(status.HTTP_404_NOT_FOUND, f"Congelação do exame {exame_id} não encontrada.")
    return congelacao


def _exigir_em_andamento(congelacao: Dict[str, Any]) -> None:
    """Depois de concluída, a congelação não é editada (409)."""
    if congelacao["concluido_em"] is not None:
        raise _erro(
            status.HTTP_409_CONFLICT,
            f"A congelação {congelacao['numero_interno']} já foi concluída e não pode ser alterada.",
        )


async def _auditar(
    db: AsyncSession,
    usuario: str,
    acao: str,
    antes: Dict[str, Any],
    depois: Dict[str, Any],
    ip_origem: Optional[str],
) -> None:
    """Registra a mudança da congelação em `audit_logs`, com o estado anterior e o novo."""
    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao=acao,
        recurso=f"exame:{depois['exame_id']}",
        dados_anteriores=_estado_auditado(antes),
        dados_novos={"numero_interno": depois["numero_interno"], **_estado_auditado(depois)},
        ip_origem=ip_origem,
    )


async def listar_fila(provider: CongelacaoProviderInterface) -> List[Dict[str, Any]]:
    """Fila da Congelação: os CO ainda não concluídos, do recebido há mais tempo ao mais novo."""
    return [_para_resposta(item) for item in await provider.listar_fila(ETAPA_CONGELACAO)]


async def obter_congelacao(
    exame_id: int,
    provider: CongelacaoProviderInterface,
    solicitacao_provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    """
    Dados do CO para a tela, com os dados do AGHU lidos na hora (nome, sexo, data), sem gravá-los.

    Se o AGHU não responder, a tela continua com os dados locais e um aviso.
    """
    congelacao = await _exigir_congelacao(exame_id, provider)
    aghu: Optional[Dict[str, Any]] = None
    aviso_aghu: Optional[str] = None
    try:
        solicitacao = await solicitacao_provider.obter_solicitacao_por_codigo(congelacao["codigo_solicitacao"])
    except HTTPException as erro:
        logger.warning("AGHU indisponível ao abrir a congelação %s: %s", exame_id, erro.detail)
        solicitacao = None
        aviso_aghu = "Não foi possível ler o AGHU agora. Nome, sexo e data não estão disponíveis."
    if solicitacao is not None:
        aghu = {
            "nome_paciente": solicitacao.get("nome_paciente"),
            "prontuario": solicitacao.get("prontuario"),
            "sexo": solicitacao.get("sexo"),
            "data_solicitacao": solicitacao.get("data_solicitacao"),
        }
    elif aviso_aghu is None:
        aviso_aghu = "A solicitação não foi encontrada no AGHU."
    return {**_para_resposta(congelacao), "aghu": aghu, "aviso_aghu": aviso_aghu}


async def atualizar_congelacao(
    exame_id: int,
    entrada: Dict[str, Any],
    usuario: str,
    ip_origem: Optional[str],
    provider: CongelacaoProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    """
    Grava residente, patologista, quantidade de lâminas e laudo (só os campos enviados).

    Mudar o laudo depois de marcado como registrado no AGHU desfaz a marcação, para ser copiado de novo.
    """
    antes = await _exigir_congelacao(exame_id, provider)
    _exigir_em_andamento(antes)
    alteracoes: Dict[str, Any] = {}
    for campo in CAMPOS_EDITAVEIS:
        if campo not in entrada:
            continue
        valor = entrada[campo]
        if campo != "qtde_laminas":
            valor = _texto_ou_nulo(valor)
        if valor != antes[campo]:
            alteracoes[campo] = valor
    if "laudo_texto" in alteracoes and antes["laudo_copiado_aghu"]:
        alteracoes.update({"laudo_copiado_aghu": False, "laudo_copiado_por": None, "laudo_copiado_em": None})
    if not alteracoes:
        return _para_resposta(antes)
    depois = await provider.salvar(exame_id, alteracoes)
    await _auditar(db, usuario, "ATUALIZAR_CONGELACAO", antes, depois, ip_origem)
    return _para_resposta(depois)


async def marcar_laudo_registrado(
    exame_id: int,
    registrado: bool,
    usuario: str,
    ip_origem: Optional[str],
    provider: CongelacaoProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    """Marca (ou desmarca) que o laudo foi colado no AGHU pelo usuário, com quem marcou e quando."""
    antes = await _exigir_congelacao(exame_id, provider)
    _exigir_em_andamento(antes)
    if registrado and not antes["laudo_texto"]:
        raise _erro(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Escreva o laudo antes de marcar que ele foi registrado no AGHU.",
        )
    if registrado == antes["laudo_copiado_aghu"]:
        return _para_resposta(antes)
    alteracoes = (
        {"laudo_copiado_aghu": True, "laudo_copiado_por": usuario, "laudo_copiado_em": _agora()}
        if registrado
        else {"laudo_copiado_aghu": False, "laudo_copiado_por": None, "laudo_copiado_em": None}
    )
    depois = await provider.salvar(exame_id, alteracoes)
    await _auditar(db, usuario, "MARCAR_LAUDO_AGHU", antes, depois, ip_origem)
    return _para_resposta(depois)


async def concluir_congelacao(
    exame_id: int,
    usuario: str,
    ip_origem: Optional[str],
    provider: CongelacaoProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    """Tira o CO da fila da Congelação e o encerra: segue para o Arquivo."""
    antes = await _exigir_congelacao(exame_id, provider)
    _exigir_em_andamento(antes)
    faltando = _faltando_para_concluir(antes)
    if faltando:
        raise _erro(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Para concluir a congelação, informe: {', '.join(faltando)}.",
        )
    depois = await provider.salvar(exame_id, {"concluido_em": _agora()}, etapa_atual=ETAPA_ARQUIVO)
    await _auditar(db, usuario, "CONCLUIR_CONGELACAO", antes, depois, ip_origem)
    return _para_resposta(depois)
