"""Testes da Imuno-histoquímica — Fila e Rotina Técnica (RF013, UC017)."""
import pytest
from sqlalchemy import select

from src.models.audit_log import AuditLog
from src.models.exame import Exame
from src.models.macroscopia_processamento import Cassete
from src.models.microscopia_ihq import PedidoComplemento
from tests.test_recebimento import (  # noqa: F401 (fixtures)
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

BASE_IHQ = "/api/ihq"


async def receber_ihq_externa(api, usar_provider_fixo) -> int:
    usar_provider_fixo(item_fixo(**ITEM_IHQ_EXTERNO), origem="Paciente Externo")
    resp = await receber(
        api,
        "9100001",
        montar_exame(
            "IHQ",
            caminho_externo="IHQ_EXTERNA",
            referencia_externa="Hosp. Origem - Bloco B2",
        ),
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["exames"][0]["id"]


async def test_rotas_ihq_exigem_token(anonimo):
    assert (await anonimo.get(f"{BASE_IHQ}/fila")).status_code == 401
    assert (await anonimo.get(f"{BASE_IHQ}/anticorpos")).status_code == 401
    assert (await anonimo.get(f"{BASE_IHQ}/exames/1")).status_code == 401


async def test_listar_anticorpos_da_lista_fechada(api):
    resp = await api.get(f"{BASE_IHQ}/anticorpos")
    assert resp.status_code == 200
    nomes = [item["nome"] for item in resp.json()]
    assert "Ki-67" in nomes
    assert "MUC4" in nomes


async def test_ihq_recebido_chega_e_conclui_rotina_para_microscopia(api, banco):
    resp = await receber(api, IHQ, montar_exame("IHQ", referencia_hp="HP-0123/25"))
    assert resp.status_code == 201, resp.text
    ihq_id = resp.json()["exames"][0]["id"]

    fila_inicial = (await api.get(f"{BASE_IHQ}/fila")).json()
    assert [i["exame_id"] for i in fila_inicial["a_receber"]] == [ihq_id]
    assert fila_inicial["fila"] == []

    # Confirma chegada na IHQ
    chegada = await api.post(f"{BASE_IHQ}/fila/confirmar-chegada/{ihq_id}")
    assert chegada.status_code == 200
    assert chegada.json()["etapa_atual"] == "IHQ"

    fila_apos = (await api.get(f"{BASE_IHQ}/fila")).json()
    assert fila_apos["a_receber"] == []
    assert [i["exame_id"] for i in fila_apos["fila"]] == [ihq_id]
    assert fila_apos["fila"][0]["situacao"] == "A_FAZER"

    # Detalhe traz catálogo e etapas
    detalhe = (await api.get(f"{BASE_IHQ}/exames/{ihq_id}")).json()
    assert detalhe["referencia_hp"] == "HP-0123/25"
    assert [e["rotulo"] for e in detalhe["etapas"]] == ["Recepção", "IHQ", "Microscopia", "Laudo", "Arquivo"]
    anticorpo_ids = [a["id"] for a in detalhe["catalogo_anticorpos"][:3]]

    # Tentar concluir sem preencher rotina retorna 422
    assert (await api.post(f"{BASE_IHQ}/exames/{ihq_id}/concluir")).status_code == 422

    # Salvar rotina técnica
    salvo = await api.put(
        f"{BASE_IHQ}/exames/{ihq_id}/rodada",
        json={
            "blocos": [{"identificacao": "Bloco A1"}],
            "anticorpo_ids": anticorpo_ids,
            "tecnico_id": USUARIO,
            "qtde_laminas": 3,
        },
    )
    assert salvo.status_code == 200, salvo.text
    rodada = salvo.json()["rodadas"][0]
    assert rodada["situacao"] == "EM_ANDAMENTO"
    assert rodada["qtde_laminas"] == 3
    assert len(rodada["anticorpos"]) == 3

    fila_com_painel = (await api.get(f"{BASE_IHQ}/fila")).json()["fila"]
    assert len(fila_com_painel[0]["anticorpos_nomes"]) == 3

    # Concluir rotina: vai para Microscopia
    concluido = await api.post(f"{BASE_IHQ}/exames/{ihq_id}/concluir")
    assert concluido.status_code == 200, concluido.text
    assert concluido.json()["rodadas"][0]["situacao"] == "LAMINAS_PRONTAS"
    assert concluido.json()["etapa_atual"] == "MICROSCOPIA"

    # Sai da fila da IHQ e entra na fila da Microscopia
    assert (await api.get(f"{BASE_IHQ}/fila")).json()["fila"] == []
    fila_micro = (await api.get("/api/microscopia/fila")).json()
    assert [i["exame_id"] for i in fila_micro["fila"]] == [ihq_id]

    acoes = [log.acao for log in await consultar(banco, select(AuditLog))]
    assert "CONFIRMAR_CHEGADA_IHQ" in acoes
    assert "ATUALIZAR_ROTINA_IHQ" in acoes
    assert "CONCLUIR_ROTINA_IHQ" in acoes


async def test_ihq_externa_entra_direto_na_fila_e_exibe_rede_terceirizada_do_hp(
    api, banco, usar_provider_fixo
):
    # Recebe o HP antes de trocar o provider para o item externo
    resp_hp = await receber(api, SO_HP, "HP")
    hp_id = resp_hp.json()["exames"][0]["id"]

    ihq_id = await receber_ihq_externa(api, usar_provider_fixo)

    fila = (await api.get(f"{BASE_IHQ}/fila")).json()
    assert [i["exame_id"] for i in fila["fila"]] == [ihq_id]

    async with banco.async_session_maker() as sessao:
        ex_ihq = await sessao.get(Exame, ihq_id)
        ex_ihq.exame_origem_id = hp_id
        sessao.add(
            Cassete(
                exame_id=hp_id,
                codigo="A",
                amostra_numero=1,
                amostra_topografia="Cólon",
                fragmentos="2",
            )
        )
        sessao.add(
            PedidoComplemento(
                exame_id=hp_id,
                tipo="REDE_TERCEIRIZADA",
                instituicao_externa="A.C. Camargo",
                descricao="Painel molecular",
                situacao="ABERTO",
                registrado_por=USUARIO,
            )
        )
        await sessao.commit()

    detalhe = (await api.get(f"{BASE_IHQ}/exames/{ihq_id}")).json()
    assert detalhe["exame_origem"]["exame_id"] == hp_id
    assert len(detalhe["cassetes_hp"]) == 1
    assert detalhe["rede_terceirizada"]["instituicao_externa"] == "A.C. Camargo"
