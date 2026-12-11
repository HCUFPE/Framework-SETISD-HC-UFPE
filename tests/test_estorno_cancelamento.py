"""Testes do estorno do recebimento, do cancelamento do exame e do recebimento externo (UC004, UC010, RF022)."""
import json

import pytest
from sqlalchemy import select

from src.models.audit_log import AuditLog
from src.models.exame import Exame, NaoConformidade
from src.models.macroscopia_processamento import FluxoExame
from tests.test_recebimento import (  # noqa: F401 (fixtures)
    CO,
    EXTERNO_SEM_PRONTUARIO,
    SO_HP,
    URL,
    anonimo,
    api,
    banco,
    consultar,
    csv_de_exemplo,
    exame,
    receber,
    relogio_fixo,
)

pytestmark = pytest.mark.asyncio


def tela(exame_id: int) -> str:
    """URL da tela de estorno e cancelamento."""
    return f"/api/recebimento/exames/{exame_id}/estorno-cancelamento"


async def receber_hp(api) -> dict:
    """Recebe o HP de exemplo e devolve o exame gravado."""
    resposta = await receber(api, SO_HP, "HP")
    assert resposta.status_code == 201, resposta.text
    return resposta.json()["exames"][0]


async def motivo(api, exame_id: int, lista: str, descricao: str) -> int:
    """Id do motivo da lista (motivos_estorno ou motivos_cancelamento)."""
    dados = (await api.get(tela(exame_id))).json()
    return next(item["id"] for item in dados[lista] if item["descricao"] == descricao)


async def test_exige_token(anonimo):
    assert (await anonimo.get(tela(1))).status_code == 401
    assert (await anonimo.post("/api/recebimento/exames/1/estorno", json={"motivo_id": 1})).status_code == 401


async def test_tela_mostra_trilha_e_permite_estorno_antes_da_macroscopia(api):
    hp = await receber_hp(api)
    dados = (await api.get(tela(hp["id"]))).json()
    assert dados["numero_interno"] == hp["numero_interno"]
    assert dados["paciente"]  # Nome lido do AGHU.
    assert [etapa["rotulo"] for etapa in dados["trilha"]] == [
        "Recepção", "Macroscopia", "Processamento", "Microscopia", "Laudo", "Arquivo"
    ]
    assert [etapa["atual"] for etapa in dados["trilha"]][:2] == [True, False]
    assert dados["pode_estornar"] is True
    assert dados["aviso"] == "Ainda não chegou à Macroscopia"
    assert "Recebido por engano" in [item["descricao"] for item in dados["motivos_estorno"]]
    assert "Cancelado no AGHU (status CA)" in [item["descricao"] for item in dados["motivos_cancelamento"]]
    # Os motivos do estorno e do cancelamento não entram na devolução da Recepção.
    devolucao = (await api.get("/api/recebimento/motivos-nao-conformidade")).json()
    assert "Recebido por engano" not in [item["descricao"] for item in devolucao]


async def test_estorno_tira_das_filas_e_o_novo_recebimento_mantem_o_numero(api, banco):
    hp = await receber_hp(api)
    motivo_id = await motivo(api, hp["id"], "motivos_estorno", "Recebido por engano")
    resposta = await api.post(f"/api/recebimento/exames/{hp['id']}/estorno", json={"motivo_id": motivo_id})
    assert resposta.status_code == 200, resposta.text

    gravado = (await consultar(banco, select(Exame).where(Exame.id == hp["id"])))[0]
    assert gravado.etapa_atual == "ESTORNADO"
    nc = (await consultar(banco, select(NaoConformidade).where(NaoConformidade.exame_id == hp["id"])))[0]
    assert (nc.acao, nc.momento, nc.situacao) == ("ESTORNO", "APOS_RECEBIMENTO", "AGUARDANDO_NOVA_AMOSTRA")
    log = (await consultar(banco, select(AuditLog).where(AuditLog.acao == "ESTORNAR_RECEBIMENTO")))[0]
    assert log.categoria == "NEGOCIO_CLINICO" and log.recurso == f"exame:{hp['id']}" and log.ip_origem
    assert json.loads(log.dados_novos)["etapa_atual"] == "ESTORNADO"

    # A solicitação volta a ser recebível, com a prévia do mesmo nº.
    conferencia = (await api.get(f"{URL}/{SO_HP}")).json()
    assert conferencia["exames"][0]["recebido"] is None
    assert conferencia["exames"][0]["numero_interno_previsto"] == hp["numero_interno"]

    de_novo = await receber(api, SO_HP, "HP")
    assert de_novo.status_code == 201, de_novo.text
    assert de_novo.json()["exames"][0]["numero_interno"] == hp["numero_interno"]
    assert de_novo.json()["exames"][0]["id"] == hp["id"]
    nc = (await consultar(banco, select(NaoConformidade).where(NaoConformidade.exame_id == hp["id"])))[0]
    assert nc.situacao == "RECEBIDA_DEPOIS"


async def test_depois_da_chegada_na_macroscopia_so_cancela(api, banco):
    hp = await receber_hp(api)
    async with banco.async_session_maker() as sessao:
        sessao.add(FluxoExame(exame_id=hp["id"], etapa_atual="MACROSCOPIA", recebido_setor_por="tec"))
        await sessao.commit()

    dados = (await api.get(tela(hp["id"]))).json()
    assert dados["pode_estornar"] is False
    assert dados["aviso"] == "Já chegou à Macroscopia: só cancelamento"
    motivo_id = await motivo(api, hp["id"], "motivos_estorno", "Recebido por engano")
    negado = await api.post(f"/api/recebimento/exames/{hp['id']}/estorno", json={"motivo_id": motivo_id})
    assert negado.status_code == 409


async def test_cancelamento_exige_observacao_e_encerra_o_exame(api, banco):
    hp = await receber_hp(api)
    motivo_id = await motivo(api, hp["id"], "motivos_cancelamento", "Cancelado no AGHU (status CA)")
    url = f"/api/recebimento/exames/{hp['id']}/cancelamento"

    sem_texto = await api.post(url, json={"motivo_id": motivo_id, "observacao": "  "})
    assert sem_texto.status_code == 422
    assert sem_texto.json() == {"detail": "Informe a observação do cancelamento."}

    errado = await api.post(url, json={"motivo_id": 1, "observacao": "Teste"})
    assert errado.status_code == 422  # Motivo da devolução não vale para o cancelamento.

    feito = await api.post(url, json={"motivo_id": motivo_id, "observacao": "Item CA no AGHU."})
    assert feito.status_code == 200, feito.text
    gravado = (await consultar(banco, select(Exame).where(Exame.id == hp["id"])))[0]
    assert gravado.etapa_atual == "CANCELADO"
    log = (await consultar(banco, select(AuditLog).where(AuditLog.acao == "CANCELAR_EXAME")))[0]
    assert json.loads(log.dados_novos)["observacao"] == "Item CA no AGHU."

    dados = (await api.get(tela(hp["id"]))).json()
    assert dados["situacao"] == "CANCELADO"
    assert dados["ultimo_registro"]["motivo"] == "Cancelado no AGHU (status CA)"
    assert (await api.post(url, json={"motivo_id": motivo_id, "observacao": "De novo"})).status_code == 409

    # Reflexo na tela de rejeitadas e nos indicadores.
    rejeitadas = (await api.get("/api/nao-conformidades")).json()  # Período padrão: inclui hoje.
    linha = next(item for item in rejeitadas["nao_conformidades"] if item["acao"] == "CANCELAMENTO")
    assert linha["situacao_rotulo"].startswith("Encerrada")


async def test_congelacao_iniciada_nao_pode_ser_estornada(api):
    from tests.test_congelacao import receber_co

    exame_id = await receber_co(api)
    assert (await api.get(tela(exame_id))).json()["pode_estornar"] is True
    salvo = await api.put(f"/api/congelacao/exames/{exame_id}", json={"qtde_laminas": 2})
    assert salvo.status_code == 200, salvo.text
    dados = (await api.get(tela(exame_id))).json()
    assert dados["pode_estornar"] is False
    assert [etapa["rotulo"] for etapa in dados["trilha"]] == ["Recepção", "Congelação", "Laudo", "Arquivo"]


async def test_externo_revisao_vai_para_microscopia_com_previa_do_numero(api):
    conferencia = (await api.get(f"{URL}/{EXTERNO_SEM_PRONTUARIO}")).json()
    previsto = conferencia["exames"][0]["numero_interno_previsto"]
    assert previsto.startswith("HP-")

    pedido = exame(
        "HP",
        caminho_externo="REVISAO",
        etapas_realizadas_fora=["MACROSCOPIA", "PROCESSAMENTO"],
        referencia_externa="Lab. Exemplo · 26-1234",
        numero_cmce="2026-008812",
    )
    resposta = await receber(api, EXTERNO_SEM_PRONTUARIO, pedido)
    assert resposta.status_code == 201, resposta.text
    gravado = resposta.json()["exames"][0]
    assert gravado["numero_interno"] == previsto
    assert gravado["etapa_atual"] == "MICROSCOPIA"
    assert gravado["referencia_externa"] == "Lab. Exemplo · 26-1234"

    dados = (await api.get(tela(gravado["id"]))).json()
    assert [etapa["rotulo"] for etapa in dados["trilha"]] == ["Recepção", "Microscopia", "Laudo", "Arquivo"]
    assert dados["pode_estornar"] is True
