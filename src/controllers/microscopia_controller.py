"""
Regras da Microscopia, Laudos, Complementos e Laudo de IHQ
============================================================
Cobre RF012, RF013, RF014, RF016, RF017, RF023, RF029 e UC018:
- fila da Microscopia (HP, HD, CG, CCV, IHQ e revisão externa), sem CO;
- conferência da macroscopia por amostra, correção justificada e retorno ao setor;
- elaboração de pré-laudo por residente e aprovação exclusiva por patologista;
- regra 'idem amostra 1' para múltiplos frascos e cópia/exportação de laudo;
- pedidos de complemento (novo recorte, coloração especial, revisão de peça, IHQ e rede terceirizada);
- laudo próprio da IHQ com resultados de anticorpos, nova rodada e retorno do HP de origem.
"""
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.auth import Perfil, get_perfis
from ..helpers.audit_helper import registrar_auditoria
from ..helpers.etapas_helper import construir_etapas_exame, contar_abas_filas, formatar_laudo_com_idem
from ..providers.interfaces.microscopia_provider_interface import MicroscopiaProviderInterface
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface

logger = logging.getLogger("microscopia")
CATEGORIA_AUDITORIA = "NEGOCIO_CLINICO"
DIRETORIO_PDFS_EXTERNOS = Path("data/laudos_externos")
TAMANHO_MAXIMO_PDF_BYTES = 10 * 1024 * 1024


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def _iso(momento: Optional[datetime]) -> Optional[str]:
    if momento is None:
        return None
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    return momento.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _serializar_laudo(laudo: Optional[Dict[str, Any]], amostras: Optional[List[Dict[str, Any]]] = None) -> Optional[Dict[str, Any]]:
    if laudo is None:
        return None
    copia = dict(laudo)
    for campo in ("digitado_em", "pre_laudo_em", "aprovado_em", "laudo_copiado_em", "registrado_em"):
        if campo in copia and isinstance(copia[campo], datetime):
            copia[campo] = _iso(copia[campo])
    if amostras is not None:
        copia["texto_formatado"] = formatar_laudo_com_idem(laudo.get("texto"), amostras)
    return copia


def _pode_aprovar_laudo(token_payload: Dict[str, Any]) -> bool:
    """Apenas médico patologista ou administrador pode aprovar laudos (RF002, RF014)."""
    perfis = set(get_perfis(token_payload))
    return bool(perfis & {Perfil.MEDICO_PATOLOGISTA, Perfil.ADMIN})


def _exigir_patologista(
    token_payload: Dict[str, Any],
    mensagem: str = "Apenas médico patologista pode aprovar o laudo.",
) -> None:
    if not _pode_aprovar_laudo(token_payload):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=mensagem,
        )


async def _ler_aghu(
    codigo_solicitacao: str, solicitacao_provider: SolicitacaoProviderInterface
) -> tuple[Optional[Dict[str, Any]], Optional[str]]:
    try:
        solicitacao = await solicitacao_provider.obter_solicitacao_por_codigo(codigo_solicitacao)
    except HTTPException as erro:
        logger.warning("AGHU indisponível na Microscopia: %s", erro.detail)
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


async def listar_coloracoes(
    somente_especiais: bool, provider: MicroscopiaProviderInterface
) -> List[Dict[str, Any]]:
    return await provider.listar_coloracoes(somente_especiais=somente_especiais)


async def listar_profissionais(
    perfis: Optional[List[str]], provider: MicroscopiaProviderInterface
) -> List[Dict[str, Any]]:
    return await provider.listar_profissionais(perfis=perfis)


async def listar_fila(provider: MicroscopiaProviderInterface, db: AsyncSession) -> Dict[str, Any]:
    dados = await provider.listar_fila()
    abas = await contar_abas_filas(db)
    a_receber = [{**item, "enviado_em": _iso(item.get("enviado_em"))} for item in dados["a_receber"]]
    fila = [{**item, "chegou_em": _iso(item.get("chegou_em"))} for item in dados["fila"]]
    return {"abas": abas, "a_receber": a_receber, "fila": fila}


async def confirmar_chegada(
    exame_id: int,
    usuario: str,
    ip_origem: Optional[str],
    provider: MicroscopiaProviderInterface,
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
        acao="CONFIRMAR_CHEGADA_MICROSCOPIA",
        recurso=f"exame:{exame_id}",
        dados_novos=res,
        ip_origem=ip_origem,
    )
    return res


def _formatar_detalhe_microscopia(
    detalhe: Dict[str, Any],
    aghu: Optional[Dict[str, Any]],
    aviso_aghu: Optional[str],
) -> Dict[str, Any]:
    laudo = detalhe.get("laudo")
    etapas = construir_etapas_exame(
        tipo=detalhe["tipo"],
        etapa_atual=detalhe["etapa_exame"],
        caminho_externo=detalhe.get("caminho_externo"),
        etapa_fluxo=detalhe.get("etapa_atual"),
        laudo_situacao=laudo["situacao"] if laudo else None,
        laudo_copiado_aghu=bool(laudo and laudo.get("laudo_copiado_aghu")),
        etapas_realizadas_fora=detalhe.get("etapas_realizadas_fora"),
    )
    macro = dict(detalhe["macroscopia"])
    macro["retificacoes"] = [
        {**r, "registrado_em": _iso(r.get("registrado_em"))} for r in macro.get("retificacoes", [])
    ]
    complementos = [
        {
            **c,
            "registrado_em": _iso(c.get("registrado_em")),
            "concluido_em": _iso(c.get("concluido_em")),
        }
        for c in detalhe.get("complementos", [])
    ]
    exame_origem = detalhe.get("exame_origem")
    if isinstance(exame_origem, dict) and exame_origem.get("liberado_em"):
        exame_origem = {**exame_origem, "liberado_em": _iso(exame_origem.get("liberado_em"))}
    return {
        **detalhe,
        "exame_origem": exame_origem,
        "recebido_em": _iso(detalhe.get("recebido_em")),
        "liberado_em": _iso(detalhe.get("liberado_em")),
        "arquivado_em": _iso(detalhe.get("arquivado_em")),
        "macroscopia": macro,
        "laudo": _serializar_laudo(laudo, detalhe.get("amostras")),
        "complementos": complementos,
        "etapas": etapas,
        "aghu": aghu,
        "aviso_aghu": aviso_aghu,
    }


async def obter_detalhe(
    exame_id: int,
    usuario: str,
    provider: MicroscopiaProviderInterface,
    solicitacao_provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    detalhe = await provider.obter_detalhe(exame_id, usuario)
    if detalhe is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exame não encontrado para Microscopia.",
        )
    aghu, aviso = await _ler_aghu(detalhe["codigo_solicitacao"], solicitacao_provider)
    return _formatar_detalhe_microscopia(detalhe, aghu, aviso)


async def alterar_reserva_edicao(
    exame_id: int,
    assumir: bool,
    usuario: str,
    ip_origem: Optional[str],
    provider: MicroscopiaProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    try:
        res = await provider.alterar_reserva_edicao(exame_id, usuario, assumir, _agora())
    except LookupError as erro:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="ASSUMIR_EDICAO_MICROSCOPIA" if assumir else "LIBERAR_EDICAO_MICROSCOPIA",
        recurso=f"exame:{exame_id}",
        dados_novos=res,
        ip_origem=ip_origem,
    )
    return res


async def salvar_laudo(
    exame_id: int,
    entrada: Dict[str, Any],
    usuario: str,
    ip_origem: Optional[str],
    provider: MicroscopiaProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    detalhe = await provider.obter_detalhe(exame_id, usuario)
    if detalhe is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exame não encontrado.")
    laudo_antes = detalhe.get("laudo")
    try:
        laudo_depois = await provider.salvar_laudo(exame_id, entrada, usuario, _agora())
    except LookupError as erro:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))
    except PermissionError as erro:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(erro))
    except ValueError as erro:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(erro))

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="SALVAR_LAUDO",
        recurso=f"exame:{exame_id}",
        dados_anteriores=_serializar_laudo(laudo_antes),
        dados_novos=_serializar_laudo(laudo_depois),
        ip_origem=ip_origem,
    )
    return _serializar_laudo(laudo_depois, detalhe.get("amostras"))  # type: ignore[return-value]


async def aprovar_laudo(
    exame_id: int,
    token_payload: Dict[str, Any],
    usuario: str,
    ip_origem: Optional[str],
    provider: MicroscopiaProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    _exigir_patologista(token_payload)
    detalhe = await provider.obter_detalhe(exame_id, usuario)
    if detalhe is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exame não encontrado.")
    laudo_antes = detalhe.get("laudo")
    try:
        laudo_depois = await provider.aprovar_laudo(exame_id, usuario, _agora())
    except LookupError as erro:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))
    except PermissionError as erro:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(erro))
    except ValueError as erro:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(erro))

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="APROVAR_LAUDO",
        recurso=f"exame:{exame_id}",
        dados_anteriores=_serializar_laudo(laudo_antes),
        dados_novos=_serializar_laudo(laudo_depois),
        ip_origem=ip_origem,
    )
    return _serializar_laudo(laudo_depois, detalhe.get("amostras"))  # type: ignore[return-value]


async def marcar_laudo_aghu(
    exame_id: int,
    registrado: bool,
    usuario: str,
    ip_origem: Optional[str],
    provider: MicroscopiaProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    try:
        laudo = await provider.marcar_laudo_aghu(exame_id, registrado, usuario, _agora())
    except LookupError as erro:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))
    except ValueError as erro:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(erro))

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="MARCAR_LAUDO_AGHU",
        recurso=f"exame:{exame_id}",
        dados_novos={"laudo_copiado_aghu": registrado},
        ip_origem=ip_origem,
    )
    return _serializar_laudo(laudo)  # type: ignore[return-value]


async def concluir_exame(
    exame_id: int,
    usuario: str,
    ip_origem: Optional[str],
    provider: MicroscopiaProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    try:
        res = await provider.concluir_exame(exame_id, usuario, _agora())
    except LookupError as erro:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))
    except ValueError as erro:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(erro))

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="CONCLUIR_MICROSCOPIA",
        recurso=f"exame:{exame_id}",
        dados_anteriores={"etapa_atual": "MICROSCOPIA"},
        dados_novos=res,
        ip_origem=ip_origem,
    )
    return res


async def corrigir_macroscopia(
    exame_id: int,
    nova_descricao: str,
    justificativa: str,
    token_payload: Dict[str, Any],
    usuario: str,
    ip_origem: Optional[str],
    provider: MicroscopiaProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    _exigir_patologista(token_payload, "Apenas médico patologista pode retificar a macroscopia.")
    try:
        res = await provider.corrigir_macroscopia(
            exame_id, nova_descricao.strip(), justificativa.strip(), usuario, _agora()
        )
    except LookupError as erro:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))
    except PermissionError as erro:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(erro))

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="CORRIGIR_MACROSCOPIA",
        recurso=f"exame:{exame_id}",
        dados_anteriores={"descricao_macroscopica": res["descricao_anterior"]},
        dados_novos={
            "descricao_macroscopica": res["descricao_nova"],
            "justificativa": justificativa.strip(),
            "retificacao_id": res["retificacao_id"],
        },
        ip_origem=ip_origem,
    )
    return res


async def retornar_setor(
    exame_id: int,
    tipo_retorno: str,
    motivo: str,
    usuario: str,
    ip_origem: Optional[str],
    provider: MicroscopiaProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    try:
        res = await provider.retornar_setor(exame_id, tipo_retorno, motivo.strip(), usuario, _agora())
    except LookupError as erro:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))
    except PermissionError as erro:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(erro))
    except ValueError as erro:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(erro))

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao=f"RETORNAR_{tipo_retorno}",
        recurso=f"exame:{exame_id}",
        dados_anteriores={"etapa_atual": "MICROSCOPIA"},
        dados_novos={**res, "motivo": motivo.strip()},
        ip_origem=ip_origem,
    )
    return res


async def solicitar_complemento(
    exame_id: int,
    entrada: Dict[str, Any],
    usuario: str,
    ip_origem: Optional[str],
    provider: MicroscopiaProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    try:
        criado = await provider.solicitar_complemento(exame_id, entrada, usuario, _agora())
    except LookupError as erro:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))
    except PermissionError as erro:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(erro))
    except ValueError as erro:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(erro))

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="SOLICITAR_COMPLEMENTO",
        recurso=f"exame:{exame_id}",
        dados_novos={
            "pedido_id": criado["id"],
            "tipo": criado["tipo"],
            "etapa_destino": criado["etapa_destino"],
            "descricao": criado["descricao"],
        },
        ip_origem=ip_origem,
    )
    return {
        **criado,
        "registrado_em": _iso(criado.get("registrado_em")),
        "concluido_em": _iso(criado.get("concluido_em")),
    }


async def concluir_complemento(
    pedido_id: int,
    entrada: Dict[str, Any],
    usuario: str,
    ip_origem: Optional[str],
    provider: MicroscopiaProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    try:
        concluido = await provider.concluir_complemento(pedido_id, entrada, usuario, _agora())
    except LookupError as erro:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))
    except ValueError as erro:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(erro))

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="CONCLUIR_COMPLEMENTO",
        recurso=f"complemento:{pedido_id}",
        dados_novos={
            "pedido_id": pedido_id,
            "qtde_laminas_novas": concluido.get("qtde_laminas_novas"),
        },
        ip_origem=ip_origem,
    )
    return {
        **concluido,
        "registrado_em": _iso(concluido.get("registrado_em")),
        "concluido_em": _iso(concluido.get("concluido_em")),
    }


async def cancelar_complemento(
    pedido_id: int,
    usuario: str,
    ip_origem: Optional[str],
    provider: MicroscopiaProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    try:
        cancelado = await provider.cancelar_complemento(pedido_id, usuario, _agora())
    except LookupError as erro:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))
    except ValueError as erro:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(erro))

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="CANCELAR_COMPLEMENTO",
        recurso=f"complemento:{pedido_id}",
        dados_novos={"pedido_id": pedido_id, "situacao": "CANCELADO"},
        ip_origem=ip_origem,
    )
    return {
        **cancelado,
        "registrado_em": _iso(cancelado.get("registrado_em")),
        "concluido_em": _iso(cancelado.get("concluido_em")),
    }


async def registrar_retorno_rede(
    pedido_id: int,
    data_laudo_externo: str,
    material_devolvido: bool,
    arquivo: Optional[UploadFile],
    usuario: str,
    ip_origem: Optional[str],
    provider: MicroscopiaProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    nome_original: Optional[str] = None
    caminho_salvo: Optional[str] = None
    if arquivo is not None and arquivo.filename:
        conteudo = await arquivo.read()
        if len(conteudo) > TAMANHO_MAXIMO_PDF_BYTES:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="O arquivo PDF deve ter no máximo 10 MB.",
            )
        if not conteudo.startswith(b"%PDF"):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Envie um arquivo em formato PDF válido.",
            )
        DIRETORIO_PDFS_EXTERNOS.mkdir(parents=True, exist_ok=True)
        nome_original = os.path.basename(arquivo.filename)[:150]
        nome_disco = f"rede_{pedido_id}_{uuid.uuid4().hex[:12]}.pdf"
        destino = DIRETORIO_PDFS_EXTERNOS / nome_disco
        destino.write_bytes(conteudo)
        caminho_salvo = str(destino)

    try:
        atualizado = await provider.registrar_retorno_rede(
            pedido_id,
            {
                "data_laudo_externo": data_laudo_externo,
                "material_devolvido": material_devolvido,
                "arquivo_pdf_nome": nome_original,
                "arquivo_pdf_caminho": caminho_salvo,
            },
            usuario,
            _agora(),
        )
    except LookupError as erro:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))
    except ValueError as erro:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(erro))

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="REGISTRAR_LAUDO_EXTERNO",
        recurso=f"complemento:{pedido_id}",
        dados_novos={
            "pedido_id": pedido_id,
            "data_laudo_externo": data_laudo_externo,
            "material_devolvido": material_devolvido,
            "arquivo_pdf_nome": nome_original,
        },
        ip_origem=ip_origem,
    )
    return {
        **atualizado,
        "registrado_em": _iso(atualizado.get("registrado_em")),
        "concluido_em": _iso(atualizado.get("concluido_em")),
    }


async def obter_arquivo_pdf_rede(
    pedido_id: int, provider: MicroscopiaProviderInterface
) -> tuple[Path, str]:
    pedido = await provider.obter_complemento(pedido_id)
    if pedido is None or not pedido.get("arquivo_pdf_caminho"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="PDF do laudo externo não encontrado.",
        )
    caminho = Path(pedido["arquivo_pdf_caminho"])
    if not caminho.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Arquivo PDF indisponível no servidor.",
        )
    return caminho, pedido.get("arquivo_pdf_nome") or f"laudo_externo_{pedido_id}.pdf"


# ------------------------------------------------------------------
# Laudo próprio de IHQ (Tela 22 / UC018)
# ------------------------------------------------------------------


def _formatar_detalhe_ihq(
    detalhe: Dict[str, Any],
    aghu: Optional[Dict[str, Any]],
    aviso_aghu: Optional[str],
) -> Dict[str, Any]:
    laudo = detalhe.get("laudo")
    rodadas = [
        {**r, "concluida_em": _iso(r.get("concluida_em"))}
        for r in detalhe.get("rodadas", [])
    ]
    etapas = construir_etapas_exame(
        tipo="IHQ",
        etapa_atual=detalhe["etapa_exame"],
        caminho_externo=detalhe.get("caminho_externo"),
        etapa_fluxo=detalhe.get("etapa_atual"),
        laudo_situacao=laudo["situacao"] if laudo else None,
        laudo_copiado_aghu=bool(laudo and laudo.get("laudo_copiado_aghu")),
    )
    exame_origem = detalhe.get("exame_origem")
    if isinstance(exame_origem, dict) and exame_origem.get("liberado_em"):
        exame_origem = {**exame_origem, "liberado_em": _iso(exame_origem.get("liberado_em"))}
    return {
        **detalhe,
        "exame_origem": exame_origem,
        "recebido_em": _iso(detalhe.get("recebido_em")),
        "liberado_em": _iso(detalhe.get("liberado_em")),
        "arquivado_em": _iso(detalhe.get("arquivado_em")),
        "rodadas": rodadas,
        "laudo": _serializar_laudo(laudo),
        "etapas": etapas,
        "aghu": aghu,
        "aviso_aghu": aviso_aghu,
    }


async def obter_detalhe_laudo_ihq(
    exame_id: int,
    usuario: str,
    provider: MicroscopiaProviderInterface,
    solicitacao_provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    detalhe = await provider.obter_detalhe_laudo_ihq(exame_id, usuario)
    if detalhe is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exame IHQ não encontrado.")
    aghu, aviso = await _ler_aghu(detalhe["codigo_solicitacao"], solicitacao_provider)
    return _formatar_detalhe_ihq(detalhe, aghu, aviso)


async def salvar_laudo_ihq(
    exame_id: int,
    entrada: Dict[str, Any],
    usuario: str,
    ip_origem: Optional[str],
    provider: MicroscopiaProviderInterface,
    solicitacao_provider: SolicitacaoProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    antes = await provider.obter_detalhe_laudo_ihq(exame_id, usuario)
    if antes is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exame IHQ não encontrado.")
    try:
        depois = await provider.salvar_laudo_ihq(exame_id, entrada, usuario, _agora())
    except LookupError as erro:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))
    except PermissionError as erro:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(erro))
    except ValueError as erro:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(erro))

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="SALVAR_LAUDO_IHQ",
        recurso=f"exame:{exame_id}",
        dados_anteriores=_serializar_laudo(antes.get("laudo")),
        dados_novos=_serializar_laudo(depois.get("laudo")),
        ip_origem=ip_origem,
    )
    aghu, aviso = await _ler_aghu(depois["codigo_solicitacao"], solicitacao_provider)
    return _formatar_detalhe_ihq(depois, aghu, aviso)


async def aprovar_laudo_ihq(
    exame_id: int,
    token_payload: Dict[str, Any],
    usuario: str,
    ip_origem: Optional[str],
    provider: MicroscopiaProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    _exigir_patologista(token_payload)
    antes = await provider.obter_detalhe_laudo_ihq(exame_id, usuario)
    if antes is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exame IHQ não encontrado.")
    try:
        laudo = await provider.aprovar_laudo_ihq(exame_id, usuario, _agora())
    except LookupError as erro:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))
    except PermissionError as erro:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(erro))
    except ValueError as erro:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(erro))

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="APROVAR_LAUDO_IHQ",
        recurso=f"exame:{exame_id}",
        dados_anteriores=_serializar_laudo(antes.get("laudo")),
        dados_novos=_serializar_laudo(laudo),
        ip_origem=ip_origem,
    )
    return _serializar_laudo(laudo)  # type: ignore[return-value]


async def concluir_laudo_ihq(
    exame_id: int,
    usuario: str,
    ip_origem: Optional[str],
    provider: MicroscopiaProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    try:
        res = await provider.concluir_laudo_ihq(exame_id, usuario, _agora())
    except LookupError as erro:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))
    except ValueError as erro:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(erro))

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="CONCLUIR_LAUDO_IHQ",
        recurso=f"exame:{exame_id}",
        dados_novos=res,
        ip_origem=ip_origem,
    )
    return res


async def solicitar_nova_rodada_ihq(
    exame_id: int,
    usuario: str,
    ip_origem: Optional[str],
    provider: MicroscopiaProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    try:
        res = await provider.solicitar_nova_rodada_ihq(exame_id, usuario, _agora())
    except LookupError as erro:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))
    except ValueError as erro:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(erro))

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="SOLICITAR_NOVA_RODADA_IHQ",
        recurso=f"exame:{exame_id}",
        dados_novos=res,
        ip_origem=ip_origem,
    )
    return res


async def adicionar_anticorpo_ihq(
    exame_id: int,
    anticorpo_id: int,
    usuario: str,
    ip_origem: Optional[str],
    provider: MicroscopiaProviderInterface,
    solicitacao_provider: SolicitacaoProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    try:
        depois = await provider.adicionar_anticorpo_ihq(exame_id, anticorpo_id, usuario, _agora())
    except LookupError as erro:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))
    except PermissionError as erro:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(erro))
    except ValueError as erro:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(erro))

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="ADICIONAR_ANTICORPO_IHQ",
        recurso=f"exame:{exame_id}",
        dados_novos={"anticorpo_id": anticorpo_id},
        ip_origem=ip_origem,
    )
    aghu, aviso = await _ler_aghu(depois["codigo_solicitacao"], solicitacao_provider)
    return _formatar_detalhe_ihq(depois, aghu, aviso)
