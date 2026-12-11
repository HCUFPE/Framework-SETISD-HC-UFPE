"""
Regras do estorno do recebimento e do cancelamento do exame (UC004, UC010, RF011).
=================================================================================
- Estorno: só enquanto o material não chegou ao setor seguinte (Macroscopia, Processamento) nem
  teve a congelação iniciada. O exame sai das filas, a solicitação volta a ser recebível e, quando a
  amostra voltar, o mesmo exame é recebido de novo com o mesmo nº interno. O estorno no AGHU é
  feito no próprio AGHU (acesso só de leitura).
- Cancelamento: possível em qualquer etapa, com observação obrigatória. Tira só este exame do fluxo;
  os exames vinculados não mudam. O cancelamento no AGHU também é feito no próprio AGHU.

Os dois viram não conformidade depois do recebimento (APOS_RECEBIMENTO) e vão para `audit_logs`.
A regra exata entre estorno e cancelamento ainda está em aberto na especificação (P7).
"""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..helpers.audit_helper import registrar_auditoria
from ..models.exame import (
    ACAO_CANCELAMENTO,
    ACAO_ESTORNO,
    CAMINHO_REVISAO,
    ETAPA_ARQUIVO,
    ETAPA_CANCELADO,
    ETAPA_ESTORNADO,
    MOMENTO_APOS_RECEBIMENTO,
    MOTIVOS_CANCELAMENTO,
    MOTIVOS_ESTORNO,
    SITUACAO_NC_AGUARDANDO,
    SITUACAO_NC_NOVA_SOLICITACAO,
)
from ..providers.interfaces.estorno_cancelamento_provider_interface import EstornoCancelamentoProviderInterface
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface

FUSO_HOSPITAL = ZoneInfo("America/Recife")
CATEGORIA_AUDITORIA = "NEGOCIO_CLINICO"
TAMANHO_MAXIMO_OBSERVACAO = 1000

ROTULOS = {
    "RECEPCAO": "Recepção",
    "CONGELACAO": "Congelação",
    "MACROSCOPIA": "Macroscopia",
    "PROCESSAMENTO": "Processamento",
    "IHQ": "IHQ",
    "MICROSCOPIA": "Microscopia",
    "LAUDO": "Laudo",
    "ARQUIVO": "Arquivo",
}
# Etapa do fluxo de Macroscopia/Processamento -> etapa da trilha.
ETAPA_DA_TRILHA = {
    "MACROSCOPIA": "MACROSCOPIA",
    "AGUARDANDO_PROCESSAMENTO": "PROCESSAMENTO",
    "PROCESSAMENTO": "PROCESSAMENTO",
    "AGUARDANDO_MICROSCOPIA": "MICROSCOPIA",
    "MICROSCOPIA": "MICROSCOPIA",
    "ARQUIVO": "ARQUIVO",
}


def _agora() -> datetime:
    """Momento atual em UTC. Isolada para os testes controlarem o relógio."""
    return datetime.now(timezone.utc)


def _erro(codigo: int, mensagem: str) -> HTTPException:
    """Erro no formato padrão `{"detail": "..."}`."""
    return HTTPException(status_code=codigo, detail=mensagem)


def _utc(momento: Optional[datetime]) -> Optional[datetime]:
    """Garante o fuso UTC (o SQLite devolve as datas sem fuso, sempre em UTC)."""
    if momento is None:
        return None
    return momento.replace(tzinfo=timezone.utc) if momento.tzinfo is None else momento.astimezone(timezone.utc)


def _iso(momento: Optional[datetime]) -> Optional[str]:
    """ISO 8601 UTC."""
    momento = _utc(momento)
    return momento.strftime("%Y-%m-%dT%H:%M:%SZ") if momento else None


def _a(rotulo: str) -> str:
    """Preposição com artigo: "ao Processamento", "à Macroscopia"."""
    return f"ao {rotulo}" if rotulo in ("Processamento", "Laudo", "Arquivo") else f"à {rotulo}"


def _etapas_do_caminho(exame: Dict[str, Any]) -> List[str]:
    """Caminho do exame pelos setores, como na trilha da tela."""
    if exame["tipo"] == "CO":
        return ["RECEPCAO", "CONGELACAO", "LAUDO", "ARQUIVO"]
    if exame["caminho_externo"] == CAMINHO_REVISAO:
        return ["RECEPCAO", "MICROSCOPIA", "LAUDO", "ARQUIVO"]
    if exame["tipo"] == "IHQ":
        return ["RECEPCAO", "IHQ", "MICROSCOPIA", "LAUDO", "ARQUIVO"]
    if exame["tipo"] in ("CG", "CCV"):
        return ["RECEPCAO", "PROCESSAMENTO", "MICROSCOPIA", "LAUDO", "ARQUIVO"]
    return ["RECEPCAO", "MACROSCOPIA", "PROCESSAMENTO", "MICROSCOPIA", "LAUDO", "ARQUIVO"]


def _etapa_na_trilha(exame: Dict[str, Any]) -> str:
    """Em que ponto da trilha o exame está."""
    if exame["etapa_fluxo"]:
        return ETAPA_DA_TRILHA.get(exame["etapa_fluxo"], "RECEPCAO")
    if exame["tipo"] == "CO":
        if exame["congelacao_concluida"]:
            return "ARQUIVO"
        return "LAUDO" if exame["tem_laudo"] else "CONGELACAO"
    if exame["etapa_atual"] == ETAPA_ARQUIVO:
        return "ARQUIVO"
    # O externo de revisão ou de IHQ entra direto na etapa escolhida (RF022).
    return exame["etapa_atual"] if exame["etapa_atual"] in ("MICROSCOPIA", "IHQ") else "RECEPCAO"


def _situacao(exame: Dict[str, Any]) -> str:
    """ATIVO, ESTORNADO ou CANCELADO."""
    if exame["etapa_atual"] == ETAPA_CANCELADO:
        return "CANCELADO"
    if exame["etapa_atual"] == ETAPA_ESTORNADO:
        return "ESTORNADO"
    return "ATIVO"


def _avaliar_estorno(exame: Dict[str, Any], caminho: List[str], atual: str) -> Dict[str, Any]:
    """Se o estorno ainda é possível e o texto do selo da tela."""
    if exame["tipo"] == "CO":
        if exame["congelacao_iniciada"] or exame["congelacao_concluida"]:
            return {"pode_estornar": False, "aviso": "Congelação já iniciada: só cancelamento"}
        return {"pode_estornar": True, "aviso": "Congelação ainda não iniciada"}
    if atual == "RECEPCAO":
        proximo = ROTULOS[caminho[1]]
        return {"pode_estornar": True, "aviso": f"Ainda não chegou {_a(proximo)}"}
    if exame["etapa_fluxo"] is None and atual in ("MICROSCOPIA", "IHQ"):
        return {"pode_estornar": True, "aviso": f"Ainda não iniciado na {ROTULOS[atual]}"}
    return {"pode_estornar": False, "aviso": f"Já chegou {_a(ROTULOS[atual])}: só cancelamento"}


async def _exigir_exame(exame_id: int, provider: EstornoCancelamentoProviderInterface) -> Dict[str, Any]:
    """Exame ou 404."""
    exame = await provider.obter_exame(exame_id)
    if exame is None:
        raise _erro(status.HTTP_404_NOT_FOUND, "Exame não encontrado.")
    return exame


async def obter_tela(
    exame_id: int,
    provider: EstornoCancelamentoProviderInterface,
    solicitacao_provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    """Cabeçalho, trilha, se o estorno ainda é possível e as listas de motivos."""
    exame = await _exigir_exame(exame_id, provider)
    caminho = _etapas_do_caminho(exame)
    atual = _etapa_na_trilha(exame)
    situacao = _situacao(exame)
    estorno = (
        _avaliar_estorno(exame, caminho, atual)
        if situacao == "ATIVO"
        else {"pode_estornar": False, "aviso": "Recebimento estornado" if situacao == "ESTORNADO" else "Exame cancelado"}
    )

    paciente = None
    try:
        solicitacao = await solicitacao_provider.obter_solicitacao_por_codigo(exame["codigo_solicitacao"])
        paciente = solicitacao["nome_paciente"] if solicitacao else None
    except Exception:
        paciente = None  # AGHU fora do ar não impede estornar nem cancelar.

    ultimo = next(
        (registro for registro in reversed(exame["nao_conformidades"]) if registro["acao"] in (ACAO_ESTORNO, ACAO_CANCELAMENTO)),
        None,
    )
    posicao = caminho.index(atual) if atual in caminho else 0
    return {
        "exame_id": exame["id"],
        "numero_interno": exame["numero_interno"],
        "tipo": exame["tipo"],
        "paciente": paciente,
        "codigo_solicitacao": exame["codigo_solicitacao"],
        "recebido_em": _iso(exame["recebido_em"]),
        "recebido_por": exame["recebido_por"],
        "recebido_por_nome": await provider.obter_nome_usuario(exame["recebido_por"]) or exame["recebido_por"],
        "situacao": situacao,
        "trilha": [
            {
                "etapa": etapa,
                "rotulo": ROTULOS[etapa],
                "atual": situacao == "ATIVO" and indice == posicao,
                "concluida": situacao == "ATIVO" and indice < posicao,
            }
            for indice, etapa in enumerate(caminho)
        ],
        **estorno,
        "ultimo_registro": (
            {
                "acao": ultimo["acao"],
                "motivo": ultimo["motivo"],
                "observacao": ultimo["detalhamento"],
                "registrado_por": ultimo["registrado_por"],
                "registrado_em": _iso(ultimo["registrado_em"]),
            }
            if ultimo and situacao != "ATIVO"
            else None
        ),
        "motivos_estorno": await provider.garantir_motivos(MOTIVOS_ESTORNO),
        "motivos_cancelamento": await provider.garantir_motivos(MOTIVOS_CANCELAMENTO),
    }


async def _validar_motivo(
    motivo_id: int, observacao: Optional[str], permitidos: List[str], provider: EstornoCancelamentoProviderInterface
) -> Dict[str, Any]:
    """O motivo tem de ser da lista da ação; "Outra" exige observação."""
    motivos = {motivo["id"]: motivo for motivo in await provider.garantir_motivos(permitidos)}
    motivo = motivos.get(motivo_id)
    if motivo is None:
        raise _erro(status.HTTP_422_UNPROCESSABLE_ENTITY, "Selecione um motivo válido.")
    if motivo["exige_detalhamento"] and not observacao:
        raise _erro(status.HTTP_422_UNPROCESSABLE_ENTITY, "Descreva o motivo na observação.")
    return motivo


def _limpar(observacao: Optional[str]) -> Optional[str]:
    """Observação sem espaços nas bordas, ou None."""
    texto = (observacao or "").strip()
    if len(texto) > TAMANHO_MAXIMO_OBSERVACAO:
        raise _erro(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"A observação pode ter no máximo {TAMANHO_MAXIMO_OBSERVACAO} caracteres.",
        )
    return texto or None


async def _registrar(
    exame: Dict[str, Any],
    acao: str,
    nova_etapa: str,
    motivo: Dict[str, Any],
    observacao: Optional[str],
    situacao_nc: str,
    usuario: str,
    ip_origem: Optional[str],
    provider: EstornoCancelamentoProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    """Grava a não conformidade, tira o exame do fluxo e audita."""
    momento = _agora()
    registro = await provider.registrar(
        exame["id"],
        nova_etapa,
        {
            "codigo_solicitacao": exame["codigo_solicitacao"],
            "tipo_exame": exame["tipo"],
            "exame_id": exame["id"],
            "momento": MOMENTO_APOS_RECEBIMENTO,
            "acao": acao,
            "motivo_id": motivo["id"],
            "detalhamento": observacao,
            "situacao": situacao_nc,
            # O cancelamento encerra a não conformidade: não há amostra a esperar.
            "resolvida_por": usuario if situacao_nc != SITUACAO_NC_AGUARDANDO else None,
            "resolvida_em": momento if situacao_nc != SITUACAO_NC_AGUARDANDO else None,
        },
        usuario,
        momento,
    )
    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="ESTORNAR_RECEBIMENTO" if acao == ACAO_ESTORNO else "CANCELAR_EXAME",
        recurso=f"exame:{exame['id']}",
        dados_anteriores={"etapa_atual": exame["etapa_atual"], "etapa_fluxo": exame["etapa_fluxo"]},
        dados_novos={
            "etapa_atual": nova_etapa,
            "numero_interno": exame["numero_interno"],
            "motivo": motivo["descricao"],
            "observacao": observacao,
            "nao_conformidade_id": registro["id"],
        },
        ip_origem=ip_origem,
    )
    return {"exame_id": exame["id"], "numero_interno": exame["numero_interno"], "situacao": nova_etapa, "nao_conformidade_id": registro["id"]}


async def estornar(
    exame_id: int,
    motivo_id: int,
    observacao: Optional[str],
    usuario: str,
    ip_origem: Optional[str],
    provider: EstornoCancelamentoProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    """Estorna o recebimento: o exame sai das filas e aguarda a amostra voltar (mesmo nº)."""
    exame = await _exigir_exame(exame_id, provider)
    if _situacao(exame) != "ATIVO":
        raise _erro(status.HTTP_409_CONFLICT, "O exame já foi estornado ou cancelado.")
    caminho = _etapas_do_caminho(exame)
    avaliacao = _avaliar_estorno(exame, caminho, _etapa_na_trilha(exame))
    if not avaliacao["pode_estornar"]:
        raise _erro(status.HTTP_409_CONFLICT, f"Não é possível estornar: {avaliacao['aviso'].lower()}.")
    observacao = _limpar(observacao)
    motivo = await _validar_motivo(motivo_id, observacao, MOTIVOS_ESTORNO, provider)
    return await _registrar(
        exame, ACAO_ESTORNO, ETAPA_ESTORNADO, motivo, observacao, SITUACAO_NC_AGUARDANDO, usuario, ip_origem, provider, db
    )


async def cancelar(
    exame_id: int,
    motivo_id: int,
    observacao: Optional[str],
    usuario: str,
    ip_origem: Optional[str],
    provider: EstornoCancelamentoProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    """Cancela só este exame, em qualquer etapa. A observação é obrigatória."""
    exame = await _exigir_exame(exame_id, provider)
    if _situacao(exame) != "ATIVO":
        raise _erro(status.HTTP_409_CONFLICT, "O exame já foi estornado ou cancelado.")
    observacao = _limpar(observacao)
    if not observacao:
        raise _erro(status.HTTP_422_UNPROCESSABLE_ENTITY, "Informe a observação do cancelamento.")
    motivo = await _validar_motivo(motivo_id, observacao, MOTIVOS_CANCELAMENTO, provider)
    return await _registrar(
        exame,
        ACAO_CANCELAMENTO,
        ETAPA_CANCELADO,
        motivo,
        observacao,
        SITUACAO_NC_NOVA_SOLICITACAO,
        usuario,
        ip_origem,
        provider,
        db,
    )
