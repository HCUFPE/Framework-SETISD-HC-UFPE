from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..helpers.audit_helper import registrar_auditoria
from ..models.exame import Amostra, Exame, ProcedimentoHp, ETAPA_RECEPCAO
from ..models.macroscopia_processamento import Cassete, FluxoExame, Lamina

FUSO_HOSPITAL = ZoneInfo("America/Recife")
CATEGORIA_AUDITORIA = "NEGOCIO_CLINICO"
TIPOS_MACROSCOPIA = ("HP", "CO")


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def _formatar_hora_local(dt: Optional[datetime]) -> str:
    if not dt:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    local = dt.astimezone(FUSO_HOSPITAL)
    hoje = _agora().astimezone(FUSO_HOSPITAL).date()
    if local.date() == hoje:
        return f"Hoje {local.strftime('%H:%M')}"
    return local.strftime("%d/%m %H:%M")


def _proxima_etapa_cassetes(cassetes: List[Cassete]) -> str:
    if not cassetes:
        return "Sem cassetes"
    qtd = len(cassetes)
    label = f"{qtd} cassete" if qtd == 1 else f"{qtd} cassetes"
    for c in cassetes:
        if not c.histotecnico_em:
            return f"{label} · histotécnico"
        if not c.inclusao_em:
            return f"{label} · inclusão"
        if not c.corte_em:
            return f"{label} · corte"
        if not c.coloracao_he_em:
            return f"{label} · coloração HE"
        if not c.montagem_em:
            return f"{label} · montagem"
    return f"{label} · pronto para Microscopia"


async def listar_fila_setor(
    setor: str, usuario_atual: str, db: AsyncSession
) -> Dict[str, Any]:
    # Contadores para as abas superiores
    res_exames_hp = await db.execute(
        select(Exame).where(
            Exame.etapa_atual == ETAPA_RECEPCAO,
            Exame.tipo.in_(TIPOS_MACROSCOPIA),
            Exame.deleted_at.is_(None),
        )
    )
    todos_exames = res_exames_hp.scalars().all()
    exames_por_id = {e.id: e for e in todos_exames}

    res_fluxos = await db.execute(select(FluxoExame))
    fluxos = res_fluxos.scalars().all()
    fluxo_por_exame = {f.exame_id: f for f in fluxos}

    # Procedimentos e amostras para exibir o material na fila
    res_procs = await db.execute(select(ProcedimentoHp))
    procs_por_id = {p.id: p.descricao for p in res_procs.scalars().all()}

    res_amostras = await db.execute(select(Amostra).where(Amostra.recebida.is_(True)))
    amostras_por_exame: Dict[int, List[Amostra]] = {}
    for a in res_amostras.scalars().all():
        amostras_por_exame.setdefault(a.exame_id, []).append(a)

    res_cassetes = await db.execute(select(Cassete))
    cassetes_por_exame: Dict[int, List[Cassete]] = {}
    for c in res_cassetes.scalars().all():
        cassetes_por_exame.setdefault(c.exame_id, []).append(c)

    a_receber: List[Dict[str, Any]] = []
    fila: List[Dict[str, Any]] = []

    count_macro = 0
    count_proc = 0
    count_micro = 0

    for exame in todos_exames:
        fluxo = fluxo_por_exame.get(exame.id)
        amostras = amostras_por_exame.get(exame.id, [])
        proc_nome = procs_por_id.get(exame.procedimento_id) or (
            amostras[0].descricao_informada or amostras[0].descricao_material or amostras[0].sigla_exame
            if amostras
            else exame.tipo
        )
        paciente_label = f"Pront. {exame.prontuario}" if exame.prontuario else exame.origem

        # Contagem por etapa
        if fluxo is None or fluxo.etapa_atual == "MACROSCOPIA":
            count_macro += 1
        elif fluxo.etapa_atual in ("AGUARDANDO_PROCESSAMENTO", "PROCESSAMENTO"):
            count_proc += 1
        elif fluxo.etapa_atual in ("AGUARDANDO_MICROSCOPIA", "MICROSCOPIA"):
            count_micro += 1

        # 1) Exames na Macroscopia
        if setor == "macroscopia":
            if fluxo is None:
                qtd_frascos = exame.quantidade_pecas or len(amostras) or 1
                a_receber.append(
                    {
                        "id": str(exame.id),
                        "numeroInterno": exame.numero_interno,
                        "paciente": paciente_label,
                        "descricaoItens": f"{qtd_frascos} frasco(s) · {proc_nome}",
                        "origem": "Recepção",
                    }
                )
            elif fluxo.etapa_atual == "MACROSCOPIA":
                resp_status = "livre"
                if fluxo.responsavel_usuario:
                    resp_status = "voce" if fluxo.responsavel_usuario == usuario_atual else "bloqueado"

                fila.append(
                    {
                        "id": str(exame.id),
                        "numeroInterno": exame.numero_interno,
                        "urgente": bool(exame.urgente),
                        "statusBadge": (
                            {"texto": fluxo.badge_texto, "cor": fluxo.badge_cor or "blue"}
                            if fluxo.badge_texto
                            else None
                        ),
                        "substatus": fluxo.substatus,
                        "paciente": paciente_label,
                        "material": proc_nome,
                        "chegouEm": _formatar_hora_local(fluxo.chegou_setor_em),
                        "responsavelStatus": resp_status,
                        "responsavelNome": fluxo.responsavel_usuario,
                    }
                )

        # 2) Exames no Processamento
        elif setor == "processamento" and fluxo is not None:
            cassetes = cassetes_por_exame.get(exame.id, [])
            if fluxo.etapa_atual == "AGUARDANDO_PROCESSAMENTO":
                letras = ", ".join(c.codigo for c in cassetes)
                a_receber.append(
                    {
                        "id": str(exame.id),
                        "numeroInterno": exame.numero_interno,
                        "paciente": paciente_label,
                        "descricaoItens": f"{len(cassetes)} cassete(s) ({letras})",
                        "origem": "Macroscopia",
                    }
                )
            elif fluxo.etapa_atual == "PROCESSAMENTO":
                resp_status = "livre"
                if fluxo.responsavel_usuario:
                    resp_status = "voce" if fluxo.responsavel_usuario == usuario_atual else "bloqueado"

                fila.append(
                    {
                        "id": str(exame.id),
                        "numeroInterno": exame.numero_interno,
                        "urgente": bool(exame.urgente),
                        "statusBadge": (
                            {"texto": fluxo.badge_texto, "cor": fluxo.badge_cor or "blue"}
                            if fluxo.badge_texto
                            else None
                        ),
                        "substatus": fluxo.substatus,
                        "paciente": paciente_label,
                        "cassetesProximaEtapa": _proxima_etapa_cassetes(cassetes),
                        "chegouEm": _formatar_hora_local(fluxo.chegou_setor_em),
                        "responsavelStatus": resp_status,
                        "responsavelNome": fluxo.responsavel_usuario,
                    }
                )

    # Ordena urgentes no topo e mais antigos primeiro dentro de cada grupo
    fila.sort(key=lambda item: (not item["urgente"], item["id"]))

    abas = [
        {"key": "macroscopia", "label": "Macroscopia", "count": count_macro, "route": "/filas/macroscopia"},
        {"key": "processamento", "label": "Processamento", "count": count_proc, "route": "/filas/processamento"},
        {"key": "ihq", "label": "IHQ", "count": 0, "route": "/filas/ihq"},
        {"key": "microscopia", "label": "Microscopia", "count": count_micro, "route": "/filas/microscopia"},
        {"key": "citopatologia", "label": "Citopatologia", "count": 0, "route": "/filas/citopatologia"},
        {"key": "arquivo", "label": "Arquivo", "count": 0, "route": "/filas/arquivo"},
    ]

    return {"setor": setor, "abas": abas, "a_receber": a_receber, "fila": fila}


async def confirmar_chegada_setor(
    setor: str,
    caso_id: str,
    usuario: str,
    ip_origem: Optional[str],
    db: AsyncSession,
) -> Dict[str, Any]:
    exame_id = int(caso_id)
    exame = await db.get(Exame, exame_id)
    if not exame:
        raise HTTPException(status_code=404, detail="Exame não encontrado.")

    res = await db.execute(select(FluxoExame).where(FluxoExame.exame_id == exame_id))
    fluxo = res.scalar_one_or_none()
    agora = _agora()

    if setor == "macroscopia":
        if fluxo is None:
            fluxo = FluxoExame(
                exame_id=exame_id,
                etapa_atual="MACROSCOPIA",
                chegou_setor_em=agora,
                recebido_setor_por=usuario,
            )
            db.add(fluxo)
        else:
            fluxo.etapa_atual = "MACROSCOPIA"
            fluxo.chegou_setor_em = agora
            fluxo.recebido_setor_por = usuario
    elif setor == "processamento":
        if fluxo is None:
            raise HTTPException(status_code=400, detail="Exame ainda não passou pela Macroscopia.")
        fluxo.etapa_atual = "PROCESSAMENTO"
        fluxo.chegou_setor_em = agora
        fluxo.recebido_setor_por = usuario
        fluxo.responsavel_usuario = None

    await db.commit()

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao=f"CONFIRMAR_CHEGADA_{setor.upper()}",
        recurso=f"exame:{exame_id}",
        dados_novos={"setor": setor, "numero_interno": exame.numero_interno},
        ip_origem=ip_origem,
    )
    return {"status": "recebido", "setor": setor, "caso_id": caso_id}


async def obter_detalhe_macroscopia(
    caso_id: str, usuario: str, db: AsyncSession
) -> Dict[str, Any]:
    exame_id = int(caso_id)
    exame = await db.get(Exame, exame_id)
    if not exame:
        raise HTTPException(status_code=404, detail="Exame não encontrado.")

    res_fluxo = await db.execute(select(FluxoExame).where(FluxoExame.exame_id == exame_id))
    fluxo = res_fluxo.scalar_one_or_none()
    if fluxo is None:
        fluxo = FluxoExame(
            exame_id=exame_id,
            etapa_atual="MACROSCOPIA",
            chegou_setor_em=_agora(),
            recebido_setor_por=usuario,
            responsavel_usuario=usuario,
            responsavel_desde=_agora(),
        )
        db.add(fluxo)
    elif not fluxo.responsavel_usuario:
        fluxo.responsavel_usuario = usuario
        fluxo.responsavel_desde = _agora()

    await db.commit()

    res_amostras = await db.execute(
        select(Amostra).where(Amostra.exame_id == exame_id, Amostra.recebida.is_(True))
    )
    amostras = res_amostras.scalars().all()

    res_cassetes = await db.execute(select(Cassete).where(Cassete.exame_id == exame_id))
    cassetes = res_cassetes.scalars().all()

    return {
        "id": str(exame.id),
        "numeroInterno": exame.numero_interno,
        "prontuario": exame.prontuario or "Externo",
        "origem": exame.origem,
        "urgente": bool(exame.urgente),
        "responsavel": fluxo.responsavel_usuario,
        "bloqueadoPorOutro": bool(fluxo.responsavel_usuario and fluxo.responsavel_usuario != usuario),
        "mascaraUtilizada": fluxo.mascara_utilizada or "Texto livre",
        "descricaoMacroscopica": fluxo.descricao_macroscopica or "",
        "amostras": [
            {
                "numero": a.numero_amostra,
                "sigla": a.sigla_exame,
                "material": a.descricao_informada or a.descricao_material or a.nome_exame,
            }
            for a in amostras
        ],
        "cassetes": [
            {
                "id": str(c.id),
                "codigo": c.codigo,
                "amostraNumero": c.amostra_numero,
                "amostraTopografia": c.amostra_topografia,
                "fragmentos": c.fragmentos,
                "processamento": c.processamento,
                "coloracao": c.coloracao,
            }
            for c in cassetes
        ],
    }


async def salvar_macroscopia(
    caso_id: str,
    mascara_utilizada: Optional[str],
    descricao_final: str,
    cassetes_input: List[Dict[str, Any]],
    concluir: bool,
    usuario: str,
    ip_origem: Optional[str],
    db: AsyncSession,
) -> Dict[str, Any]:
    exame_id = int(caso_id)
    exame = await db.get(Exame, exame_id)
    if not exame:
        raise HTTPException(status_code=404, detail="Exame não encontrado.")

    res_fluxo = await db.execute(select(FluxoExame).where(FluxoExame.exame_id == exame_id))
    fluxo = res_fluxo.scalar_one_or_none()
    if not fluxo:
        raise HTTPException(status_code=400, detail="Exame ainda não recebido na Macroscopia.")

    if fluxo.responsavel_usuario and fluxo.responsavel_usuario != usuario:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Caso em edição por {fluxo.responsavel_usuario}.",
        )

    fluxo.mascara_utilizada = mascara_utilizada
    fluxo.descricao_macroscopica = descricao_final

    # Recria cassetes e lâminas automáticas HE
    await db.execute(delete(Lamina).where(Lamina.exame_id == exame_id))
    await db.execute(delete(Cassete).where(Cassete.exame_id == exame_id))
    await db.flush()

    laminas_criadas = []
    for c_in in cassetes_input:
        cassete = Cassete(
            exame_id=exame_id,
            codigo=c_in["codigo"].strip().upper(),
            amostra_numero=c_in["amostra_numero"],
            amostra_topografia=c_in["amostra_topografia"],
            fragmentos=c_in["fragmentos"],
            processamento=c_in.get("processamento", "Histotécnico"),
            coloracao=c_in.get("coloracao", "HE"),
        )
        db.add(cassete)
        await db.flush()

        if concluir:
            lamina_he = Lamina(
                exame_id=exame_id,
                cassete_id=cassete.id,
                cassete_codigo=cassete.codigo,
                codigo=f"{cassete.codigo}1",
                coloracao="HE",
                origem="Automática (1 por cassete)",
                situacao="Aguardando corte",
            )
            db.add(lamina_he)
            laminas_criadas.append(lamina_he.codigo)

    if concluir:
        fluxo.etapa_atual = "AGUARDANDO_PROCESSAMENTO"
        fluxo.responsavel_usuario = None
        fluxo.chegou_setor_em = _agora()

    await db.commit()

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="CONCLUIR_MACROSCOPIA" if concluir else "SALVAR_RASCUNHO_MACROSCOPIA",
        recurso=f"exame:{exame_id}",
        dados_novos={
            "numero_interno": exame.numero_interno,
            "cassetes": [c["codigo"] for c in cassetes_input],
            "laminas_geradas": laminas_criadas,
        },
        ip_origem=ip_origem,
    )

    return {
        "status": "encaminhado_processamento" if concluir else "rascunho_salvo",
        "caso_id": caso_id,
        "laminas_he_geradas": laminas_criadas,
    }


async def obter_detalhe_processamento(
    caso_id: str, usuario: str, db: AsyncSession
) -> Dict[str, Any]:
    exame_id = int(caso_id)
    exame = await db.get(Exame, exame_id)
    if not exame:
        raise HTTPException(status_code=404, detail="Exame não encontrado.")

    res_fluxo = await db.execute(select(FluxoExame).where(FluxoExame.exame_id == exame_id))
    fluxo = res_fluxo.scalar_one_or_none()
    if fluxo and not fluxo.responsavel_usuario:
        fluxo.responsavel_usuario = usuario
        fluxo.responsavel_desde = _agora()
        await db.commit()

    res_cassetes = await db.execute(select(Cassete).where(Cassete.exame_id == exame_id))
    cassetes = res_cassetes.scalars().all()

    res_laminas = await db.execute(select(Lamina).where(Lamina.exame_id == exame_id))
    laminas = res_laminas.scalars().all()

    def _fmt_etapa(dt: Optional[datetime], autor: Optional[str]) -> Optional[str]:
        if not dt:
            return None
        return f"{_formatar_hora_local(dt)} · {autor}"

    return {
        "id": str(exame.id),
        "numeroInterno": exame.numero_interno,
        "prontuario": exame.prontuario or "Externo",
        "tipo": exame.tipo,
        "responsavel": fluxo.responsavel_usuario if fluxo else usuario,
        "cassetes": [
            {
                "casseteId": str(c.id),
                "codigo": c.codigo,
                "histotecnico": _fmt_etapa(c.histotecnico_em, c.histotecnico_por),
                "inclusao": _fmt_etapa(c.inclusao_em, c.inclusao_por),
                "corte": _fmt_etapa(c.corte_em, c.corte_por),
                "coloracaoHe": _fmt_etapa(c.coloracao_he_em, c.coloracao_he_por),
                "montagem": _fmt_etapa(c.montagem_em, c.montagem_por),
            }
            for c in cassetes
        ],
        "laminas": [
            {
                "id": str(l.id),
                "codigo": l.codigo,
                "casseteCodigo": l.cassete_codigo,
                "coloracao": l.coloracao,
                "origem": l.origem,
                "situacao": l.situacao,
                "distribuirPara": l.distribuir_para,
            }
            for l in laminas
        ],
    }


async def registrar_etapa_cassete(
    caso_id: str,
    cassete_codigo: str,
    etapa: str,
    usuario: str,
    db: AsyncSession,
) -> Dict[str, Any]:
    exame_id = int(caso_id)
    res = await db.execute(
        select(Cassete).where(Cassete.exame_id == exame_id, Cassete.codigo == cassete_codigo.upper())
    )
    cassete = res.scalar_one_or_none()
    if not cassete:
        raise HTTPException(status_code=404, detail="Cassete não encontrado.")

    agora = _agora()
    setattr(cassete, f"{etapa}_em", agora)
    setattr(cassete, f"{etapa}_por", usuario)

    # Atualiza situação das lâminas do cassete automaticamente
    res_laminas = await db.execute(select(Lamina).where(Lamina.cassete_id == cassete.id))
    for lamina in res_laminas.scalars().all():
        if etapa == "corte" and lamina.situacao == "Aguardando corte":
            lamina.situacao = "Aguardando coloração"
        elif etapa == "montagem":
            lamina.situacao = "Montada"

    await db.commit()
    return {"status": "etapa_registrada", "etapa": etapa, "tecnico": usuario}


async def cadastrar_lamina_extra(
    caso_id: str,
    cassete_codigo: str,
    coloracao: str,
    quantidade: int,
    pedido_por: str,
    usuario: str,
    db: AsyncSession,
) -> Dict[str, Any]:
    exame_id = int(caso_id)
    res_cassete = await db.execute(
        select(Cassete).where(Cassete.exame_id == exame_id, Cassete.codigo == cassete_codigo.upper())
    )
    cassete = res_cassete.scalar_one_or_none()
    if not cassete:
        raise HTTPException(status_code=404, detail="Cassete não encontrado.")

    res_laminas = await db.execute(select(Lamina).where(Lamina.cassete_id == cassete.id))
    existentes = len(res_laminas.scalars().all())

    criadas = []
    for i in range(quantidade):
        codigo_lamina = f"{cassete.codigo}{existentes + i + 1}"
        lamina = Lamina(
            exame_id=exame_id,
            cassete_id=cassete.id,
            cassete_codigo=cassete.codigo,
            codigo=codigo_lamina,
            coloracao=coloracao,
            origem=f"Extra · {pedido_por} · {usuario}",
            situacao="Aguardando corte",
        )
        db.add(lamina)
        criadas.append(codigo_lamina)

    await db.commit()
    return {"status": "laminas_criadas", "codigos": criadas}


async def encaminhar_para_microscopia(
    caso_id: str, usuario: str, ip_origem: Optional[str], db: AsyncSession
) -> Dict[str, Any]:
    exame_id = int(caso_id)
    exame = await db.get(Exame, exame_id)
    res_cassetes = await db.execute(select(Cassete).where(Cassete.exame_id == exame_id))
    cassetes = res_cassetes.scalars().all()

    pendentes = [
        c.codigo
        for c in cassetes
        if not (c.corte_em and c.coloracao_he_em and c.montagem_em)
    ]
    if pendentes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Conclua corte, coloração HE e montagem dos cassetes: {', '.join(pendentes)}.",
        )

    res_fluxo = await db.execute(select(FluxoExame).where(FluxoExame.exame_id == exame_id))
    fluxo = res_fluxo.scalar_one_or_none()
    if fluxo:
        fluxo.etapa_atual = "AGUARDANDO_MICROSCOPIA"
        fluxo.responsavel_usuario = None
        fluxo.chegou_setor_em = _agora()

    await db.commit()

    await registrar_auditoria(
        db=db,
        usuario=usuario,
        categoria=CATEGORIA_AUDITORIA,
        acao="ENCAMINHAR_MICROSCOPIA",
        recurso=f"exame:{exame_id}",
        dados_novos={"numero_interno": exame.numero_interno if exame else caso_id},
        ip_origem=ip_origem,
    )
    return {"status": "encaminhado_microscopia", "caso_id": caso_id}