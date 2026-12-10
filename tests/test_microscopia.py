"""Testes da Microscopia, Laudos, Complementos e Laudo de IHQ (RF013-RF029, UC018)."""
from datetime import datetime, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from src.auth.auth import auth_handler
from src.controllers import microscopia_controller
from src.main import app
from src.models.audit_log import AuditLog
from src.models.exame import Exame
from src.models.macroscopia_processamento import Cassete, FluxoExame, Lamina
from tests.test_recebimento import (  # noqa: F401 (fixtures)
    CG_LIQUIDO,
    CO,
    EXTERNO_SEM_PRONTUARIO,
    HP_TRES_AMOSTRAS,
    IHQ,
    ITEM_IHQ_EXTERNO,
    SO_HP,
    USUARIO,
    anonimo,
    api,
    banco,
    consultar,
    csv_de_exemplo,
    exame as montar_exame,
    item_fixo,
    receber,
    relogio_fixo,
    usar_provider_fixo,
)

pytestmark = pytest.mark.asyncio

BASE = "/api/microscopia"


def _token(username: str, groups: list[str]) -> str:
    return auth_handler.create_access_token({"username": username, "groups": groups})


async def preparar_hp_na_microscopia(banco, api, codigo: str = SO_HP) -> int:
    resp = await receber(api, codigo, "HP")
    assert resp.status_code == 201, resp.text
    exame_id = resp.json()["exames"][0]["id"]
    async with banco.async_session_maker() as sessao:
        exame = await sessao.get(Exame, exame_id)
        exame.etapa_atual = "MICROSCOPIA"
        sessao.add(
            FluxoExame(
                exame_id=exame_id,
                etapa_atual="MICROSCOPIA",
                chegou_setor_em=datetime(2026, 6, 1, 16, 0, tzinfo=timezone.utc),
                recebido_setor_por=USUARIO,
                descricao_macroscopica="Fragmentos pardacentos medindo 1,0 x 0,5 cm.",
            )
        )
        cassete = Cassete(
            exame_id=exame_id,
            codigo="A",
            amostra_numero=1,
            amostra_topografia="Cólon",
            fragmentos="2",
        )
        sessao.add(cassete)
        await sessao.flush()
        sessao.add(
            Lamina(
                exame_id=exame_id,
                cassete_id=cassete.id,
                cassete_codigo="A",
                codigo="A1",
                coloracao="HE",
                origem="Automática",
                situacao="Montada",
            )
        )
        await sessao.commit()
    return exame_id


async def test_rotas_microscopia_exigem_token(anonimo):
    assert (await anonimo.get(f"{BASE}/fila")).status_code == 401
    assert (await anonimo.get(f"{BASE}/exames/1")).status_code == 401
    assert (await anonimo.get(f"{BASE}/ihq/1")).status_code == 401


async def test_fila_microscopia_nao_inclui_co_e_inclui_revisao_externa(api):
    await receber(api, CO, "CO")
    rev = await receber(
        api,
        EXTERNO_SEM_PRONTUARIO,
        montar_exame(
            "HP",
            caminho_externo="REVISAO",
            etapas_realizadas_fora=["MACROSCOPIA", "PROCESSAMENTO"],
            referencia_externa="Lab Externo 123",
        ),
    )
    assert rev.status_code == 201, rev.text
    rev_id = rev.json()["exames"][0]["id"]

    fila = (await api.get(f"{BASE}/fila")).json()["fila"]
    assert [i["exame_id"] for i in fila] == [rev_id]
    assert fila[0]["caminho_externo"] == "REVISAO"

    detalhe = (await api.get(f"{BASE}/exames/{rev_id}")).json()
    assert [e["etapa"] for e in detalhe["etapas"]] == ["RECEPCAO", "MICROSCOPIA", "LAUDO", "ARQUIVO"]


async def test_residente_elabora_pre_laudo_e_so_patologista_aprova(api, banco):
    hp_id = await preparar_hp_na_microscopia(banco, api, HP_TRES_AMOSTRAS)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as cliente_res:
        cliente_res.headers["Authorization"] = f"Bearer {_token('residente.teste', ['GLO-AP-RESIDENTE'])}"

        detalhe = await cliente_res.get(f"{BASE}/exames/{hp_id}")
        assert detalhe.status_code == 200
        assert detalhe.json()["responsavel_edicao"] == "residente.teste"

        # Salvar pré-laudo
        salvo = await cliente_res.put(
            f"{BASE}/exames/{hp_id}/laudo",
            json={
                "tipo": "DEFINITIVO",
                "situacao": "PRE_LAUDO",
                "desfecho": "DIAGNOSTICO",
                "microscopia_texto": "Fragmentos com proliferação glandular atípica.",
                "texto": "Adenocarcinoma moderadamente diferenciado.",
                "comentario_residente": "Revisar margens cirúrgicas.",
                "residente": "residente.teste",
                "patologista": "patologista.teste",
            },
        )
        assert salvo.status_code == 200, salvo.text
        assert salvo.json()["situacao"] == "PRE_LAUDO"
        assert salvo.json()["microscopia_texto"] == "Fragmentos com proliferação glandular atípica."
        assert salvo.json()["comentario_residente"] == "Revisar margens cirúrgicas."
        # Regra "idem amostra 1" para 3 amostras
        assert "Idem amostra 1." in salvo.json()["texto_formatado"]

        # Residente NÃO pode aprovar
        aprovar_res = await cliente_res.post(f"{BASE}/exames/{hp_id}/laudo/aprovar")
        assert aprovar_res.status_code == 403

    # Outro usuário vê bloqueio de edição (RF029) até assumir
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as cliente_pat:
        cliente_pat.headers["Authorization"] = f"Bearer {_token('patologista.teste', ['GLO-AP-PATOLOGISTA'])}"

        visao_pat = (await cliente_pat.get(f"{BASE}/exames/{hp_id}")).json()
        assert visao_pat["bloqueado_por_outro"] is True
        assert (await cliente_pat.post(f"{BASE}/exames/{hp_id}/laudo/aprovar")).status_code == 409

        # Assumir edição
        assumir = await cliente_pat.put(f"{BASE}/exames/{hp_id}/edicao", json={"assumir": True})
        assert assumir.status_code == 200
        assert assumir.json()["bloqueado_por_outro"] is False

        # Consulta não vaza o texto do pré-laudo (UC012)
        consulta = await api.get(f"/api/consulta/exames/{hp_id}")
        assert consulta.status_code == 200
        assert consulta.json()["estagio_laudo"] == "PRE_LAUDO"
        assert "Adenocarcinoma" not in consulta.text

        # Patologista aprova e conclui para Arquivo
        aprovado = await cliente_pat.post(f"{BASE}/exames/{hp_id}/laudo/aprovar")
        assert aprovado.status_code == 200, aprovado.text
        assert aprovado.json()["situacao"] == "APROVADO"

        # Consulta agora vê APROVADO_AGUARDANDO_AGHU sem expor texto
        consulta2 = await api.get(f"/api/consulta/exames/{hp_id}")
        assert consulta2.json()["estagio_laudo"] == "APROVADO_AGUARDANDO_AGHU"

        # Marca no AGHU e conclui
        await cliente_pat.put(f"{BASE}/exames/{hp_id}/laudo/registrado-aghu", json={"registrado": True})
        concluir = await cliente_pat.post(f"{BASE}/exames/{hp_id}/concluir")
        assert concluir.status_code == 200
        assert concluir.json()["etapa_atual"] == "ARQUIVO"


async def test_corrigir_macroscopia_e_complementos_com_pdf(api, banco, monkeypatch, tmp_path):
    monkeypatch.setattr(microscopia_controller, "DIRETORIO_PDFS_EXTERNOS", tmp_path)
    hp_id = await preparar_hp_na_microscopia(banco, api, SO_HP)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as pat:
        pat.headers["Authorization"] = f"Bearer {_token('patologista.teste', ['GLO-AP-PATOLOGISTA'])}"
        detalhe = (await pat.get(f"{BASE}/exames/{hp_id}")).json()
        cassete_id = detalhe["cassetes"][0]["id"]
        cor_id = detalhe["coloracoes_especiais"][0]["id"]

        # Correção da macroscopia cria retificação
        corr = await pat.post(
            f"{BASE}/exames/{hp_id}/corrigir-macroscopia",
            json={
                "descricao_macroscopica": "Fragmentos pardacentos medindo 1,5 x 0,8 cm (corrigido).",
                "justificativa": "Conferência de medida na revisão da peça.",
            },
        )
        assert corr.status_code == 200, corr.text
        assert corr.json()["retificacao_id"] >= 1

        # Solicitar coloração especial -> vai ao Processamento -> concluir gera lâminas novas e volta à Microscopia
        comp = await pat.post(
            f"{BASE}/exames/{hp_id}/complementos",
            json={
                "tipo": "COLORACAO_ESPECIAL",
                "cassete_id": cassete_id,
                "coloracao_id": cor_id,
                "descricao": "Pesquisa de fungos",
            },
        )
        assert comp.status_code == 201, comp.text
        pedido_id = comp.json()["id"]
        assert comp.json()["etapa_destino"] == "PROCESSAMENTO"

        concl_comp = await pat.post(f"{BASE}/complementos/{pedido_id}/concluir", json={"qtde_laminas_novas": 2})
        assert concl_comp.status_code == 200
        assert concl_comp.json()["situacao"] == "CONCLUIDO"
        assert len((await pat.get(f"{BASE}/exames/{hp_id}")).json()["laminas"]) == 3  # 1 HE + 2 novas

        # Solicitar rede terceirizada e anexar PDF (RF017)
        rede = await pat.post(
            f"{BASE}/exames/{hp_id}/complementos",
            json={"tipo": "REDE_TERCEIRIZADA", "instituicao_externa": "A.C. Camargo"},
        )
        assert rede.status_code == 201
        rede_id = rede.json()["id"]

        retorno = await pat.post(
            f"{BASE}/complementos/{rede_id}/retorno-rede",
            data={"data_laudo_externo": "2026-06-10", "material_devolvido": "true"},
            files={"arquivo": ("laudo_ac.pdf", b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n", "application/pdf")},
        )
        assert retorno.status_code == 200, retorno.text
        assert retorno.json()["arquivo_pdf_nome"] == "laudo_ac.pdf"
        assert (await pat.get(f"{BASE}/complementos/{rede_id}/pdf")).status_code == 200


async def test_citologia_nao_aceita_revisao_de_peca(api, banco):
    resp = await receber(api, CG_LIQUIDO, "CG")
    cg_id = resp.json()["exames"][0]["id"]
    async with banco.async_session_maker() as sessao:
        ex = await sessao.get(Exame, cg_id)
        ex.etapa_atual = "MICROSCOPIA"
        await sessao.commit()

    comp = await api.post(
        f"{BASE}/exames/{cg_id}/complementos",
        json={"tipo": "REVISAO_PECA", "descricao": "Tentativa inválida"},
    )
    assert comp.status_code == 422


async def test_laudo_ihq_proprio_e_retorno_do_hp_e_nova_rodada(api, banco, usar_provider_fixo):
    hp_id = await preparar_hp_na_microscopia(banco, api, SO_HP)

    # Pedido de IHQ aberto na Microscopia do HP
    ped = await api.post(
        f"{BASE}/exames/{hp_id}/complementos",
        json={"tipo": "IHQ", "descricao": "Painel mama"},
    )
    assert ped.status_code == 201

    # Recebe IHQ vinculado ao HP
    resp_ihq = await receber(api, IHQ, "IHQ")
    ihq_id = resp_ihq.json()["exames"][0]["id"]
    async with banco.async_session_maker() as sessao:
        ex_ihq = await sessao.get(Exame, ihq_id)
        ex_ihq.exame_origem_id = hp_id
        await sessao.commit()

    # Rotina da IHQ
    await api.post(f"/api/ihq/fila/confirmar-chegada/{ihq_id}")
    det_ihq = (await api.get(f"/api/ihq/exames/{ihq_id}")).json()
    ant_ids = [a["id"] for a in det_ihq["catalogo_anticorpos"][:2]]
    await api.put(
        f"/api/ihq/exames/{ihq_id}/rodada",
        json={
            "blocos": [{"cassete_id": det_ihq["cassetes_hp"][0]["id"]}],
            "anticorpo_ids": ant_ids,
            "tecnico_id": USUARIO,
            "qtde_laminas": 2,
        },
    )
    await api.post(f"/api/ihq/exames/{ihq_id}/concluir")

    # Laudo de IHQ (Tela 22 / UC018) feito pelo patologista
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as pat:
        pat.headers["Authorization"] = f"Bearer {_token('patologista.teste', ['GLO-AP-PATOLOGISTA'])}"

        tela_ihq = (await pat.get(f"{BASE}/ihq/{ihq_id}")).json()
        assert tela_ihq["exame_origem"]["exame_id"] == hp_id
        ant_registro_id = tela_ihq["rodadas"][0]["anticorpos"][0]["id"]

        # Adicionar novo anticorpo diretamente no laudo IHQ (Tela 22)
        extra_ab_id = tela_ihq["catalogo_anticorpos"][4]["id"]
        adicionado = await pat.post(
            f"{BASE}/ihq/{ihq_id}/anticorpos",
            json={"anticorpo_id": extra_ab_id},
        )
        assert adicionado.status_code == 201, adicionado.text
        assert len(adicionado.json()["rodadas"][0]["anticorpos"]) == 3

        salvo = await pat.put(
            f"{BASE}/ihq/{ihq_id}",
            json={
                "situacao": "PRE_LAUDO",
                "texto": "Perfil imuno-histoquímico compatível com adenocarcinoma.",
                "liberar_com_hp": True,
                "patologista": "patologista.teste",
                "resultados_anticorpos": [
                    {
                        "id": ant_registro_id,
                        "resultado": "Positivo",
                        "percentual_celulas": "90",
                        "intensidade": "Forte",
                        "padrao": "Nuclear",
                    }
                ],
            },
        )
        assert salvo.status_code == 200, salvo.text
        ant_salvo = salvo.json()["rodadas"][0]["anticorpos"][0]
        assert ant_salvo["resultado"] == "Positivo"
        assert ant_salvo["percentual_celulas"] == "90"
        assert ant_salvo["intensidade"] == "Forte"
        assert ant_salvo["padrao"] == "Nuclear"
        assert salvo.json()["laudo"]["liberar_com_hp"] is True

        # Aprova e conclui o IHQ -> IHQ vai ao Arquivo e HP de origem volta à Microscopia
        assert (await pat.post(f"{BASE}/ihq/{ihq_id}/aprovar")).status_code == 200
        concl = (await pat.post(f"{BASE}/ihq/{ihq_id}/concluir")).json()
        assert concl["etapa_atual"] == "ARQUIVO"
        assert concl["hp_retornado_id"] == hp_id

    # HP de origem permanece/volta na Microscopia com badge "Retorno IHQ"
    fila_micro = (await api.get(f"{BASE}/fila")).json()["fila"]
    hp_na_fila = next(item for item in fila_micro if item["exame_id"] == hp_id)
    assert hp_na_fila["badge_texto"] == "Retorno IHQ"

    # Nova rodada em outro IHQ mantém o nº e devolve para a fila da IHQ
    usar_provider_fixo(item_fixo(**ITEM_IHQ_EXTERNO), origem="Paciente Externo")
    resp_ihq2 = await receber(
        api, "9100001", montar_exame("IHQ", caminho_externo="IHQ_EXTERNA")
    )
    ihq2_id = resp_ihq2.json()["exames"][0]["id"]
    det2 = (await api.get(f"/api/ihq/exames/{ihq2_id}")).json()
    await api.put(
        f"/api/ihq/exames/{ihq2_id}/rodada",
        json={
            "blocos": [{"identificacao": "Bloco X"}],
            "anticorpo_ids": [det2["catalogo_anticorpos"][0]["id"]],
            "tecnico_id": USUARIO,
            "qtde_laminas": 1,
        },
    )
    await api.post(f"/api/ihq/exames/{ihq2_id}/concluir")
    nova = (await api.post(f"{BASE}/ihq/{ihq2_id}/nova-rodada")).json()
    assert nova["rodada_numero"] == 2
    assert nova["etapa_atual"] == "IHQ"

    acoes = [log.acao for log in await consultar(banco, select(AuditLog))]
    assert "APROVAR_LAUDO_IHQ" in acoes
    assert "CONCLUIR_LAUDO_IHQ" in acoes
    assert "SOLICITAR_NOVA_RODADA_IHQ" in acoes
