"""Testes de API do laudo macroscópico versionado (M7, change add-macroscopy-report)."""

import pytest

from tests.test_macroscopia_api import REGISTRO, eventos
from tests.test_macroscopia_retornos_api import REVISAO, na_microscopia
from tests.test_processamento_api import no_processamento
from tests.test_reception_api import token


VERSOES = "/api/ap/macroscopia/laudo/versoes"


def laudos(client, numero: str) -> list[dict]:
    return client.get(f"/api/ap/casos/{numero}", headers=token(client, "recepcionista")).json()["laudoMacroscopico"]


def corrigir(client, numero: str, usuario: str = "residente", **extra):
    corpo = {"numeroInterno": numero, "texto": "Texto corrigido.", "motivo": "Medida trocada", "versaoVigente": 1, **extra}
    return client.post(VERSOES, headers=token(client, usuario), json=corpo)


def test_conclusao_grava_versao_1_e_bancada_expoe_o_laudo(client):
    numero = no_processamento(client)
    [versao] = laudos(client, numero)
    assert versao["versao"] == 1 and versao["status"] == "CONCLUIDO" and versao["versaoAnteriorId"] is None
    assert versao["texto"].startswith(numero) and versao["autor"]["login"] == "residente"
    bancada = client.get(REGISTRO, headers=token(client, "macroscopia"), params={"numero": numero}).json()
    assert [item["versao"] for item in bancada["laudos"]] == [1]


def test_correcao_cria_nova_versao_e_preserva_a_anterior(client):
    numero = no_processamento(client)
    original = laudos(client, numero)[0]
    resposta = corrigir(client, numero, texto=original["texto"] + "\nPeso: 2 g.")
    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["vigente"]["versao"] == 2

    v1, v2 = laudos(client, numero)
    assert v1 == {**original, "status": "SUBSTITUIDO"}
    assert v2["status"] == "CONCLUIDO" and v2["versaoAnteriorId"] == v1["id"]
    assert v2["motivoCorrecao"] == "Medida trocada" and v2["autor"]["login"] == "residente"

    caso = client.get(f"/api/ap/casos/{numero}", headers=token(client, "residente")).json()
    [registro] = [item for item in caso["registros"] if item["etapa"] == "MACROSCOPIA"]
    assert registro["texto"] == v2["texto"]
    assert "Motivo: Medida trocada" in eventos(caso, "LAUDO_MACROSCOPICO_CORRIGIDO")[-1]["descricao"]
    auditoria = client.get("/api/ap/auditoria", headers=token(client, "admin")).json()
    assert any(item["acao"] == "MACROSCOPIA_LAUDO_CORRIGIDO" for item in auditoria)


@pytest.mark.parametrize("usuario", ["macroscopia", "patologista"])
def test_tecnico_e_staff_tambem_corrigem(client, usuario):
    numero = no_processamento(client)
    assert corrigir(client, numero, usuario=usuario).status_code == 200


def test_validacoes_da_correcao(client):
    numero = no_processamento(client)
    texto = laudos(client, numero)[0]["texto"]
    assert corrigir(client, numero, motivo="  ").status_code == 422
    assert corrigir(client, numero, texto=texto).status_code == 422
    assert corrigir(client, numero, usuario="recepcionista").status_code == 403
    assert corrigir(client, numero).status_code == 200
    # Versão lida desatualizada: outro usuário já corrigiu.
    assert corrigir(client, numero, texto="Outra correção.").status_code == 409
    assert len(laudos(client, numero)) == 2


def test_caso_sem_laudo_nao_aceita_correcao(client):
    from tests.test_macroscopia_api import assumido

    numero = assumido(client)
    assert corrigir(client, numero).status_code == 409


def test_falha_na_auditoria_da_correcao_reverte_a_versao(client, monkeypatch):
    numero = no_processamento(client)

    async def falhar(*args, **kwargs):
        raise RuntimeError("auditoria indisponível")

    with monkeypatch.context() as patch, pytest.raises(RuntimeError):
        patch.setattr("src.controllers.reception_controller.registrar_auditoria", falhar)
        corrigir(client, numero)
    assert [(item["versao"], item["status"]) for item in laudos(client, numero)] == [(1, "CONCLUIDO")]


def test_nova_macroscopia_apos_revisao_da_peca_gera_nova_versao(client):
    numero = na_microscopia(client)
    client.post(REVISAO, headers=token(client, "patologista"), json={"numeroInterno": numero, "motivo": "Margem"})
    cabecalho = token(client, "macroscopia")
    client.post("/api/ap/macroscopia/chegadas", headers=cabecalho, json={"codigo": numero})
    resposta = client.post("/api/ap/macroscopia/conclusao", headers=cabecalho, json={
        "numeroInterno": numero, "versao": 0, "tipoMaterial": "Pele", "sobraEmFixador": False,
        "rotaProcessamento": "MANUAL", "textoLaudo": "Revisão: margem pintada com nanquim.",
        "descricoesAmostras": [
            {"codigoAmostra": numero, "texto": "Revisado.", "justificativaSemCassete": "MATERIAL_INSUFICIENTE"},
            {"codigoAmostra": f"{numero}-F2", "texto": "Revisado.", "justificativaSemCassete": "MATERIAL_INSUFICIENTE"},
        ],
    })
    assert resposta.status_code == 200, resposta.text
    v1, v2 = laudos(client, numero)
    assert v1["status"] == "SUBSTITUIDO" and v2["versaoAnteriorId"] == v1["id"]
    assert v2["texto"] == "Revisão: margem pintada com nanquim." and "revisão da peça" in v2["motivoCorrecao"]
    assert v2["registroMacroscopiaId"] != v1["registroMacroscopiaId"]


def test_banco_de_desenvolvimento_recebe_versao_1_dos_registros_concluidos(client):
    import asyncio
    import sqlite3

    from src.providers.implementations.macroscopia_sqlite_provider import MacroscopiaSqliteProvider

    numero = no_processamento(client)
    banco = client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        conexao.execute("DELETE FROM ap_registros_diagnostico")

    async def sincronizar() -> int:
        async with client.app.state.app_db.async_session_maker() as session:
            criados = await MacroscopiaSqliteProvider(session).sincronizar_laudos_legados()
            await session.commit()
            return criados

    assert asyncio.run(sincronizar()) == 1
    assert asyncio.run(sincronizar()) == 0
    [versao] = laudos(client, numero)
    assert versao["versao"] == 1 and versao["status"] == "CONCLUIDO"


def test_correcao_com_lacuna_de_mascara_pendente_e_recusada(client):
    numero = no_processamento(client)
    resposta = corrigir(client, numero, texto=f"{numero}\n\nFragmento medindo {{{{tamanho}}}}.")
    assert resposta.status_code == 422 and "lacunas" in resposta.json()["detail"]
    assert [item["versao"] for item in laudos(client, numero)] == [1]
