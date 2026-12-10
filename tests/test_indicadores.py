"""Testes dos Indicadores e urgências (RF019, RF020, RF030)."""
from datetime import timedelta

import pytest

from src.controllers import congelacao_controller, indicadores_controller
from tests.test_administracao import adicionar, admin  # noqa: F401 (fixture)
from tests.test_congelacao import preencher_e_marcar, receber_co
from tests.test_recebimento import (  # noqa: F401 (fixtures)
    CO,
    MOMENTO_FIXO,
    SO_HP,
    anonimo,
    api,
    banco,
    csv_de_exemplo,
    devolver,
    relogio_fixo,
)

pytestmark = pytest.mark.asyncio

BASE = "/api/indicadores"
DUAS_HORAS_DEPOIS = MOMENTO_FIXO + timedelta(hours=2)


@pytest.fixture(autouse=True)
def relogio_dos_indicadores(monkeypatch):
    """Painel lido duas horas depois do recebimento do relógio fixo (01/06/2026)."""
    monkeypatch.setattr(indicadores_controller, "_agora", lambda: DUAS_HORAS_DEPOIS)
    monkeypatch.setattr(congelacao_controller, "_agora", lambda: MOMENTO_FIXO + timedelta(hours=1))


async def painel(api):
    """Lê o painel."""
    resposta = await api.get(BASE)
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


async def test_painel_exige_token(anonimo):
    assert (await anonimo.get(BASE)).status_code == 401


async def test_alerta_de_nova_congelacao_com_residente_de_plantao(api, admin):
    await adicionar(admin, "julia.prado", "RESIDENTE")
    await admin.put(
        "/api/administracao/escala-plantao",
        json={"dias": [{"dia": "2026-06-01", "residente_login": "julia.prado"}]},
    )

    dados = await painel(api)
    alerta = next(item for item in dados["alertas"] if item["codigo_solicitacao"] == CO)
    assert alerta["residente_plantao"] == "Dra. Júlia Prado"
    urgencia = next(item for item in dados["urgencias"] if item["numero"] == CO)
    assert urgencia["etapa"] == "Recepção · aguardando" and urgencia["critico"] is True


async def test_co_recebido_sai_do_alerta_e_entra_no_painel(api):
    await receber_co(api)

    dados = await painel(api)
    assert CO not in [item["codigo_solicitacao"] for item in dados["alertas"]]
    co = next(item for item in dados["urgencias"] if item["numero"] == "CO-0001/26")
    assert co["tipo"] == "Congelação"
    assert co["tempo_decorrido"] == "2h00"
    assert co["critico"] is True  # 2 h na Congelação passa do limite de 1 h.
    assert dados["cards"]["amostras_em_analise"]["valor"] == 1
    por_etapa = {item["rotulo"]: item["quantidade"] for item in dados["exames_por_etapa"]}
    assert por_etapa["Congelação"] == 1
    assert list(por_etapa)[:1] == ["Recepção"]


async def test_cards_do_mes(api):
    exame_id = await receber_co(api)
    await preencher_e_marcar(api, exame_id)
    assert (await api.post(f"/api/congelacao/exames/{exame_id}/conclusao")).status_code == 200
    await devolver(api, SO_HP)

    cards = (await painel(api))["cards"]
    assert cards["amostras_em_analise"]["valor"] == 0
    assert cards["liberados_no_prazo"]["valor"] == 100
    assert cards["liberados_no_prazo"]["detalhe"] == "junho · 1 de 1"
    assert cards["fora_do_prazo"]["valor"] == 0
    assert cards["rejeitadas_ou_canceladas"]["valor"] == 1
    assert cards["rejeitadas_ou_canceladas"]["detalhe"] == "junho · 1 não conformidade"
