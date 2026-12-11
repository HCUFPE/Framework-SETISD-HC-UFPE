"""
Regras da Imuno-histoquímica — Rotina Técnica (RF013, UC017).
==============================================================
Gerencia a fila da IHQ (a fazer, em andamento, lâminas prontas), a associação de
blocos do HP de origem, a seleção de anticorpos do painel e o encaminhamento à Microscopia.
"""
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..helpers.audit_helper import registrar_auditoria
from ..helpers.etapas_helper import construir_etapas_exame, contar_abas_filas
from ..providers.interfaces.ihq_provider_interface import IhqProviderInterface
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface

logger = logging.getLogger("ihq")
CATEGORIA_AUDITORIA = "NEGOCIO_CLINICO"


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def _iso(momento: Optional[datetime]) -> Optional[str]:
    if momento is None:
        return None
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    return momento.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _serializar_datas(dados: Dict[str, Any]) -> Dict[str, Any]:
    copia = dict(dados)
    for campo in ("recebido_em", "chegou_em", "concluida_em", "registrado_em"):
        if campo in copia and isinstance(copia[campo], datetime):
            copia[campo] = _iso(copia[campo])
    return copia


async def listar_anticorpos(provider: IhqProviderInterface) -> List[Dict[str, Any]]:
    return await provider.listar_anticorpos()


async def listar_fila(provider: IhqProviderInterface, db: AsyncSession) -> Dict[str, Any]:
    dados = await provider.listar_fila()
    abas = await contar_abas_filas(db)
    return {
        "abas": abas,
        "a_receber": [_serializar_datas(item) for item in dados["a_receber"]],
        "fila": [_serializar_datas(item) for item in dados["fila"]],
    }


async def confirmar_chegada(
    exame_id: int,
    usuario: str,
    ip_origem: Optional[str],
    provider: IhqProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    try:
        res = await provider.confirmar_chegada(exame_id, usuario, _agora())
    except LookupError as erro:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))
    except ValueError as erro:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(erro))

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="CONFIRMAR_CHEGADA_IHQ",
        recurso=f"exame:{exame_id}",
        dados_anteriores={"etapa_atual": "RECEPCAO"},
        dados_novos=res,
        ip_origem=ip_origem,
    )
    return res


def _formatar_detalhe(
    detalhe: Dict[str, Any],
    aghu: Optional[Dict[str, Any]],
    aviso_aghu: Optional[str],
) -> Dict[str, Any]:
    rodadas = []
    for r in detalhe["rodadas"]:
        rodadas.append(
            {
                **r,
                "concluida_em": _iso(r["concluida_em"]),
                "registrado_em": _iso(r["registrado_em"]),
            }
        )
    rede = detalhe["rede_terceirizada"]
    if rede:
        rede = {**rede, "registrado_em": _iso(rede["registrado_em"])}

    return {
        **detalhe,
        "recebido_em": _iso(detalhe["recebido_em"]),
        "rodadas": rodadas,
        "rede_terceirizada": rede,
        "etapas": construir_etapas_exame(
            tipo="IHQ",
            etapa_atual=detalhe["etapa_atual"],
            caminho_externo=detalhe.get("caminho_externo"),
        ),
        "aghu": aghu,
        "aviso_aghu": aviso_aghu,
    }


async def _ler_aghu(
    codigo_solicitacao: str, solicitacao_provider: SolicitacaoProviderInterface
) -> tuple[Optional[Dict[str, Any]], Optional[str]]:
    try:
        solicitacao = await solicitacao_provider.obter_solicitacao_por_codigo(codigo_solicitacao)
    except HTTPException as erro:
        logger.warning("AGHU indisponível na IHQ: %s", erro.detail)
        return None, "Não foi possível ler os dados do paciente no AGHU agora."
    if solicitacao is None:
        return None, "Solicitação não encontrada no AGHU."
    return {
        "nome_paciente": solicitacao.get("nome_paciente"),
        "prontuario": solicitacao.get("prontuario"),
        "sexo": solicitacao.get("sexo"),
        "data_nascimento": solicitacao.get("data_nascimento"),
        "data_solicitacao": solicitacao.get("data_solicitacao"),
        "informacoes_clinica": solicitacao.get("informacoes_clinica"),
    }, None


async def obter_detalhe(
    exame_id: int,
    provider: IhqProviderInterface,
    solicitacao_provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    detalhe = await provider.obter_detalhe(exame_id)
    if detalhe is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exame IHQ não encontrado.")
    aghu, aviso = await _ler_aghu(detalhe["codigo_solicitacao"], solicitacao_provider)
    return _formatar_detalhe(detalhe, aghu, aviso)


async def salvar_rodada(
    exame_id: int,
    entrada: Dict[str, Any],
    usuario: str,
    ip_origem: Optional[str],
    provider: IhqProviderInterface,
    solicitacao_provider: SolicitacaoProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    antes = await provider.obter_detalhe(exame_id)
    if antes is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exame IHQ não encontrado.")
    try:
        depois = await provider.salvar_rodada(exame_id, entrada, usuario, _agora())
    except LookupError as erro:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))
    except ValueError as erro:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(erro))

    rodada_antes = antes["rodadas"][0] if antes["rodadas"] else None
    rodada_depois = depois["rodadas"][0] if depois["rodadas"] else None
    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="ATUALIZAR_ROTINA_IHQ",
        recurso=f"exame:{exame_id}",
        dados_anteriores={
            "situacao": rodada_antes["situacao"] if rodada_antes else None,
            "qtde_laminas": rodada_antes["qtde_laminas"] if rodada_antes else None,
            "anticorpos": [a["nome"] for a in rodada_antes["anticorpos"]] if rodada_antes else [],
        },
        dados_novos={
            "numero_interno": depois["numero_interno"],
            "situacao": rodada_depois["situacao"] if rodada_depois else None,
            "tecnico_id": rodada_depois["tecnico_id"] if rodada_depois else None,
            "qtde_laminas": rodada_depois["qtde_laminas"] if rodada_depois else None,
            "anticorpos": [a["nome"] for a in rodada_depois["anticorpos"]] if rodada_depois else [],
        },
        ip_origem=ip_origem,
    )
    aghu, aviso = await _ler_aghu(depois["codigo_solicitacao"], solicitacao_provider)
    return _formatar_detalhe(depois, aghu, aviso)


async def concluir_rodada(
    exame_id: int,
    usuario: str,
    ip_origem: Optional[str],
    provider: IhqProviderInterface,
    solicitacao_provider: SolicitacaoProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    try:
        depois = await provider.concluir_rodada(exame_id, usuario, _agora())
    except LookupError as erro:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))
    except ValueError as erro:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(erro))

    rodada = depois["rodadas"][0] if depois["rodadas"] else {}
    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="CONCLUIR_ROTINA_IHQ",
        recurso=f"exame:{exame_id}",
        dados_anteriores={"etapa_atual": "IHQ", "situacao": "EM_ANDAMENTO"},
        dados_novos={
            "numero_interno": depois["numero_interno"],
            "etapa_atual": "MICROSCOPIA",
            "rodada": rodada.get("numero"),
            "qtde_laminas": rodada.get("qtde_laminas"),
        },
        ip_origem=ip_origem,
    )
    aghu, aviso = await _ler_aghu(depois["codigo_solicitacao"], solicitacao_provider)
    return _formatar_detalhe(depois, aghu, aviso)
