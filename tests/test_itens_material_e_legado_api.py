"""Códigos opacos dos itens (cassetes e lâminas) e casos legados da demonstração.

Recurso comum à Macroscopia e ao Processamento: o código parte do maior sufixo em uso,
convive com códigos legados e sobrevive a duas gravações simultâneas (PT-0010, HC5 RNF005).
"""

import sqlite3

from src.helpers.item_material_helper import proximo_codigo, sufixo_sequencial
from src.providers.implementations.macroscopia_sqlite_provider import MacroscopiaSqliteProvider
from src.providers.implementations.processamento_sqlite_provider import ProcessamentoSqliteProvider
from tests.test_macroscopia_api import CASSETES, assumido
from tests.test_macroscopia_retornos_api import REVISAO
from tests.test_processamento_api import BANCADA, LAMINAS, assumido as assumido_no_processamento
from tests.test_reception_api import token


def test_proximo_codigo_parte_do_maior_sufixo_e_ignora_legados():
    existentes = ["HP-0001/26-C1", "HP-0001/26-C3", "HP-0001/26-A", "HP-0001/26-A-01", "HP-0001/26-L7"]
    assert proximo_codigo("HP-0001/26", "C", existentes) == "HP-0001/26-C4"
    assert proximo_codigo("HP-0001/26", "L", existentes) == "HP-0001/26-L8"
    assert proximo_codigo("HP-0001/26", "L", []) == "HP-0001/26-L1"
    # Outro caso com o mesmo prefixo de texto não entra na conta.
    assert proximo_codigo("HP-0001/26", "C", ["HP-0001/26-F2-C9"]) == "HP-0001/26-C1"
    assert sufixo_sequencial("HP-0005/26-A-01", "HP-0005/26", "L") is None


def _codigo_existente_na_primeira_vez(classe, metodo: str, monkeypatch, codigo_ocupado: callable):
    """Simula a gravação concorrente: a primeira leitura devolve um código que já está em uso."""
    original = getattr(classe, metodo)
    chamadas = {"n": 0}

    async def concorrente(self, caso_numero):
        chamadas["n"] += 1
        if chamadas["n"] == 1:
            return codigo_ocupado(caso_numero)
        return await original(self, caso_numero)

    monkeypatch.setattr(classe, metodo, concorrente)
    return chamadas


def test_cassete_com_codigo_ja_usado_refaz_a_gravacao(client, monkeypatch):
    numero = assumido(client)
    cabecalho = token(client, "macroscopia")
    primeiro = client.post(CASSETES, headers=cabecalho, json={"numeroInterno": numero, "codigoAmostra": numero})
    assert primeiro.status_code == 200, primeiro.text
    chamadas = _codigo_existente_na_primeira_vez(
        MacroscopiaSqliteProvider, "proximo_codigo_cassete", monkeypatch, lambda caso: f"{caso}-C1",
    )
    segundo = client.post(CASSETES, headers=cabecalho, json={"numeroInterno": numero, "codigoAmostra": numero})
    assert segundo.status_code == 200, segundo.text
    assert chamadas["n"] == 2
    assert [item["codigo"] for item in segundo.json()["cassetes"]] == [f"{numero}-C1", f"{numero}-C2"]


def test_conflito_persistente_de_codigo_responde_409(client, monkeypatch):
    numero = assumido(client)
    cabecalho = token(client, "macroscopia")
    client.post(CASSETES, headers=cabecalho, json={"numeroInterno": numero, "codigoAmostra": numero})

    async def sempre_ocupado(self, caso_numero):
        return f"{caso_numero}-C1"

    monkeypatch.setattr(MacroscopiaSqliteProvider, "proximo_codigo_cassete", sempre_ocupado)
    resposta = client.post(CASSETES, headers=cabecalho, json={"numeroInterno": numero, "codigoAmostra": numero})
    assert resposta.status_code == 409 and "simultânea" in resposta.json()["detail"]


def test_lamina_com_codigo_ja_usado_refaz_a_gravacao(client, monkeypatch):
    numero = assumido_no_processamento(client)
    cabecalho = token(client, "processamento")
    cassete = client.get(BANCADA, headers=cabecalho, params={"numero": numero}).json()["cassetes"][0]["codigo"]
    corpo = {"numeroInterno": numero, "codigoCassete": cassete, "coloracao": "HE"}
    assert client.post(LAMINAS, headers=cabecalho, json=corpo).status_code == 200
    chamadas = _codigo_existente_na_primeira_vez(
        ProcessamentoSqliteProvider, "proximo_codigo_lamina", monkeypatch, lambda caso: f"{caso}-L1",
    )
    resposta = client.post(LAMINAS, headers=cabecalho, json=corpo)
    assert resposta.status_code == 200, resposta.text
    assert chamadas["n"] == 2
    assert sorted(item["codigo"] for item in resposta.json()["laminas"]) == [f"{numero}-L1", f"{numero}-L2"]


def test_bancada_do_processamento_abre_caso_com_laminas_legadas(demo_client):
    corpo = demo_client.get(BANCADA, headers=token(demo_client, "processamento"), params={"numero": "HP-0005/26"})
    assert corpo.status_code == 200, corpo.text
    assert {item["codigo"] for item in corpo.json()["laminas"]} >= {"HP-0005/26-A-01", "HP-0005/26-B-01"}
    assert corpo.json()["editavel"] is False


def test_caso_legado_da_demo_aceita_revisao_da_peca(demo_client):
    resposta = demo_client.post(REVISAO, headers=token(demo_client, "patologista"),
                                json={"numeroInterno": "HP-0005/26", "motivo": "Margem não avaliável"})
    assert resposta.status_code == 200, resposta.text


def test_macro_legada_vira_registro_concluido_sem_duplicar_no_detalhe(demo_client):
    banco = demo_client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        linhas = conexao.execute(
            "SELECT caso_numero, situacao, rota_processamento, sobra_em_fixador FROM ap_registros_macroscopia "
            "WHERE caso_numero = 'HP-0005/26'"
        ).fetchall()
        laudos = conexao.execute(
            "SELECT COUNT(*) FROM ap_registros_diagnostico WHERE caso_numero = 'HP-0005/26'"
        ).fetchone()[0]
    assert linhas == [("HP-0005/26", "CONCLUIDO", "HISTOTECNICO", 1)]
    assert laudos == 1
    caso = demo_client.get("/api/ap/casos/HP-0005/26", headers=token(demo_client, "macroscopia")).json()
    macros = [item for item in caso["registros"] if item["etapa"] == "MACROSCOPIA"]
    assert len(macros) == 1 and macros[0]["registroMacroscopiaId"]
    assert "BIÓPSIA DE CÓLON" in macros[0]["texto"]
    # Caso ainda na Macroscopia não recebe registro legado.
    with sqlite3.connect(banco) as conexao:
        assert conexao.execute(
            "SELECT COUNT(*) FROM ap_registros_macroscopia WHERE caso_numero = 'HP-0009/26'"
        ).fetchone()[0] == 0
