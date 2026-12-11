"""Testes da relação de rejeitadas e não conformidades (RF011, RF019, UC013)."""
import pytest

from tests.test_recebimento import (  # noqa: F401 (fixtures usadas pelos testes)
    BASE as BASE_RECEBIMENTO,
    CO,
    SO_HP,
    anonimo,
    api,
    banco,
    csv_de_exemplo,
    devolver,
    motivo_id,
    receber,
    relogio_fixo,
)

pytestmark = pytest.mark.asyncio

BASE = "/api/nao-conformidades"
DIA = {"de": "2026-06-01", "ate": "2026-06-01"}  # Dia do relógio fixo dos testes.


async def relacao(api, **filtros):
    """Busca a relação do dia fixo com os filtros informados."""
    resposta = await api.get(BASE, params={**DIA, **filtros})
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


async def test_rotas_exigem_token(anonimo):
    assert (await anonimo.get(BASE)).status_code == 401
    assert (await anonimo.get(f"{BASE}/exportar")).status_code == 401


async def test_devolucao_aparece_pendente_com_resumo(api):
    assert (await devolver(api, SO_HP)).status_code == 201

    dados = await relacao(api)
    assert dados["resumo"]["total"] == 1
    assert dados["resumo"]["pendentes"] == 1
    linha = dados["nao_conformidades"][0]
    assert linha["codigo_solicitacao"] == SO_HP
    assert linha["acao_rotulo"] == "Devolvido"
    assert linha["situacao_rotulo"] == "Pendente"
    assert linha["origem"]
    assert dados["resumo"]["motivo_mais_frequente"] == {"motivo": linha["motivo"], "quantidade": 1}


async def test_recebida_depois_sai_dos_pendentes_mas_segue_na_relacao(api):
    await devolver(api, SO_HP)
    assert (await receber(api, SO_HP, "HP")).status_code == 201

    dados = await relacao(api)
    assert dados["resumo"] == {**dados["resumo"], "total": 1, "pendentes": 0}
    assert dados["nao_conformidades"][0]["situacao_rotulo"] == "Resolvida 01/06"

    assert (await relacao(api, situacao="PENDENTE"))["resumo"]["total"] == 0
    assert (await relacao(api, situacao="RESOLVIDA"))["resumo"]["total"] == 1


async def test_filtros_de_motivo_e_origem(api):
    await devolver(api, SO_HP)
    await devolver(api, CO)
    primeiro = await motivo_id(api)

    assert (await relacao(api, motivo_id=primeiro))["resumo"]["total"] == 2
    assert (await relacao(api, motivo_id=primeiro + 1))["resumo"]["total"] == 0

    todas = await relacao(api)
    origem = todas["origens"][0]
    filtrada = await relacao(api, origem=origem)
    assert filtrada["nao_conformidades"]
    assert all(linha["origem"] == origem for linha in filtrada["nao_conformidades"])


async def test_material_sem_solicitacao_aparece_como_registrado(api):
    corpo = {"motivo_id": await motivo_id(api), "identificacao_material": "Frasco 'útero', sem guia"}
    assert (await api.post(f"{BASE_RECEBIMENTO}/nao-conformidades", json=corpo)).status_code == 201

    linha = (await relacao(api))["nao_conformidades"][0]
    assert linha["codigo_solicitacao"] is None
    assert linha["acao_rotulo"] == "Registrado"
    assert linha["identificacao_material"] == "Frasco 'útero', sem guia"


async def test_periodo_invertido_retorna_400_com_detalhe(api):
    resposta = await api.get(BASE, params={"de": "2026-06-02", "ate": "2026-06-01"})
    assert resposta.status_code == 400
    assert resposta.json() == {"detail": "A data inicial não pode ser depois da data final."}


async def test_exportar_csv_com_os_mesmos_filtros(api):
    await devolver(api, SO_HP)

    resposta = await api.get(f"{BASE}/exportar", params=DIA)
    assert resposta.status_code == 200
    assert resposta.headers["content-type"].startswith("text/csv")
    assert "nao_conformidades_2026-06-01_a_2026-06-01.csv" in resposta.headers["content-disposition"]
    texto = resposta.content.decode("utf-8")
    assert texto.startswith("﻿Data;Solicitação;")
    linhas = texto.strip().splitlines()
    assert len(linhas) == 2
    assert SO_HP in linhas[1] and "Pendente" in linhas[1]
