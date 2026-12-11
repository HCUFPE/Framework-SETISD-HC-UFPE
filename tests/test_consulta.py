"""Testes da Consulta e histórico (RF018, UC012): busca pelos identificadores e detalhe."""
import pytest

from src.dependencies import _get_solicitacao_csv_provider
from tests.test_congelacao import DADOS_COMPLETOS, receber_co
from tests.test_recebimento import (  # noqa: F401 (fixtures usadas pelos testes)
    SO_HP,
    USUARIO,
    anonimo,
    api,
    banco,
    csv_de_exemplo,
    devolver,
    numero,
    receber,
    relogio_fixo,
)

pytestmark = pytest.mark.asyncio

BASE = "/api/consulta"


async def receber_hp(api) -> int:
    """Recebe o HP da solicitação de exemplo e devolve o id do exame."""
    resposta = await receber(api, SO_HP, "HP")
    assert resposta.status_code == 201, resposta.text
    return resposta.json()["exames"][0]["id"]


async def buscar(api, termo: str):
    """Faz a busca da consulta."""
    return await api.get(f"{BASE}/exames", params={"termo": termo})


async def test_rotas_da_consulta_exigem_token(anonimo):
    assert (await anonimo.get(f"{BASE}/exames", params={"termo": "HP-0001/26"})).status_code == 401
    assert (await anonimo.get(f"{BASE}/exames/1")).status_code == 401


async def test_as_cinco_formas_de_busca_retornam_o_mesmo_exame(api):
    exame_id = await receber_hp(api)
    solicitacao = await _get_solicitacao_csv_provider().obter_solicitacao_por_codigo(SO_HP)

    termos = [
        numero(1),  # nº interno
        f"{numero(1)}-1",  # etiqueta interna do frasco
        SO_HP,  # nº da solicitação
        f"{SO_HP}001",  # código de barras do AGHU com a amostra
        solicitacao["prontuario"],
        solicitacao["nome_paciente"],
    ]
    for termo in termos:
        resposta = await buscar(api, termo)
        assert resposta.status_code == 200, (termo, resposta.text)
        assert [item["exame_id"] for item in resposta.json()["exames"]] == [exame_id], termo


async def test_busca_sem_resultado_e_nome_curto(api):
    vazio = await buscar(api, "HP-9999/26")
    assert vazio.status_code == 200
    assert vazio.json()["total"] == 0

    curto = await buscar(api, "ab")
    assert curto.status_code == 400
    assert "3 letras" in curto.json()["detail"]


async def test_detalhe_traz_resumo_arvore_e_historico(api):
    exame_id = await receber_hp(api)

    resposta = await api.get(f"{BASE}/exames/{exame_id}")
    assert resposta.status_code == 200, resposta.text
    dados = resposta.json()
    assert dados["numero_interno"] == numero(1)
    assert dados["codigo_solicitacao"] == SO_HP
    assert dados["etapa_atual"] == "RECEPCAO"
    assert dados["estagio_laudo"] == "SEM_LAUDO"
    assert dados["tempo_total"]
    assert dados["amostras"] and all("cassetes" in amostra for amostra in dados["amostras"])

    recebido = dados["historico"][-1]
    assert recebido["evento"] == f"Recebido · nº {numero(1)} · checklist completo"
    assert recebido["responsavel"] == USUARIO
    assert recebido["setor"] == "Recepção"


async def test_nao_conformidade_resolvida_aparece_no_historico(api):
    assert (await devolver(api, SO_HP)).status_code == 201
    exame_id = await receber_hp(api)

    historico = (await api.get(f"{BASE}/exames/{exame_id}")).json()["historico"]
    ncs = [item for item in historico if item["tipo"] == "NAO_CONFORMIDADE"]
    assert len(ncs) == 1
    assert "resolvida 01/06" in ncs[0]["evento"]


async def test_recepcao_ve_o_estagio_do_laudo_sem_o_texto(api):
    exame_id = await receber_co(api)
    assert (await api.put(f"/api/congelacao/exames/{exame_id}", json=DADOS_COMPLETOS)).status_code == 200

    resposta = await api.get(f"{BASE}/exames/{exame_id}")
    dados = resposta.json()
    assert dados["estagio_laudo"] == "PRE_LAUDO"
    assert dados["patologista"] == DADOS_COMPLETOS["patologista_id"]
    assert DADOS_COMPLETOS["laudo_texto"] not in resposta.text


async def test_exame_inexistente_retorna_404_com_detalhe(api):
    resposta = await api.get(f"{BASE}/exames/999")
    assert resposta.status_code == 404
    assert resposta.json() == {"detail": "Exame não encontrado."}


async def test_sem_termo_traz_a_lista_inicial_dos_mais_recentes(api):
    vazia = await api.get(f"{BASE}/exames")
    assert vazia.status_code == 200, vazia.text
    assert vazia.json() == {"termo": "", "total": 0, "exames": []}

    exame_id = await receber_hp(api)
    for parametros in ({}, {"termo": "   "}):
        resposta = await api.get(f"{BASE}/exames", params=parametros)
        assert resposta.status_code == 200, resposta.text
        corpo = resposta.json()
        assert corpo["termo"] == ""
        assert [item["exame_id"] for item in corpo["exames"]] == [exame_id]
        assert corpo["exames"][0]["nome_paciente"] is None  # A lista inicial não lê o AGHU.
