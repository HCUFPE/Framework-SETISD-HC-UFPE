"""Testes de API da não conformidade na bancada e dos retornos à Macroscopia (M6)."""

import sqlite3

import pytest

from tests.test_macroscopia_api import FILA, REGISTRO, assumido, eventos, formulario, ocorrencias
from tests.test_processamento_api import CONCLUIR, SUGERIDAS
from tests.test_processamento_api import assumido as assumido_no_processamento
from tests.test_reception_api import token


NC = "/api/ap/macroscopia/nao-conformidades"
REVISAO = "/api/ap/macroscopia/revisoes-peca"


def nao_conformidade(client, numero: str, salvou: bool, tipo: str = "QUANTIDADE_FRASCOS_DIVERGENTE", **extra):
    return client.post(NC, headers=token(client, "macroscopia"), json={
        "numeroInterno": numero, "tipo": tipo, "macroSalvaNoAghu": salvou, **extra,
    })


def na_microscopia(client) -> str:
    """HP que passou por Macroscopia e Processamento e aguarda a Microscopia."""
    numero = assumido_no_processamento(client)
    cabecalho = token(client, "processamento")
    client.post(SUGERIDAS, headers=cabecalho, json={"numeroInterno": numero})
    resposta = client.post(CONCLUIR, headers=cabecalho, json={"numeroInterno": numero})
    assert resposta.status_code == 200, resposta.text
    return numero


def fila(client) -> dict[str, dict]:
    return {item["numeroInterno"]: item for item in client.get(FILA, headers=token(client, "macroscopia")).json()}


def registros_gravados(client, numero: str) -> int:
    banco = client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        return conexao.execute("SELECT COUNT(*) FROM ap_registros_macroscopia WHERE caso_numero = ?", (numero,)).fetchone()[0]


# --- Não conformidade na bancada -------------------------------------------------------

def test_devolucao_antes_de_salvar_no_aghu_preserva_rascunho_e_sai_da_fila(client):
    numero = assumido(client)
    rascunho = client.put(REGISTRO, headers=token(client, "macroscopia"), json=formulario(numero))
    assert rascunho.status_code == 200, rascunho.text

    resposta = nao_conformidade(client, numero, salvou=False)
    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    assert corpo["desfecho"] == "DEVOLVER_RECEPCAO" and corpo["caso"]["status"] == "DEVOLVIDO"
    assert corpo["devolucao"]["situacao"] == "AGUARDANDO_NOVA_AMOSTRA"
    assert ocorrencias(client, numero)[-1] == ("MACROSCOPIA", 2, "DISPENSADA")
    assert numero not in fila(client)
    assert registros_gravados(client, numero) == 1

    caso = client.get(f"/api/ap/casos/{numero}", headers=token(client, "recepcionista")).json()
    nc = eventos(caso, "NAO_CONFORMIDADE")[-1]
    assert nc["setor"] == "Macroscopia" and "identificada na Macroscopia" in nc["descricao"]
    devolucoes = client.get("/api/ap/devolucoes", headers=token(client, "recepcionista")).json()
    assert any(item["id"] == corpo["devolucao"]["id"] for item in devolucoes)


def test_regularizacao_da_devolucao_cria_nova_ocorrencia_na_fila(client):
    numero = assumido(client)
    devolucao = nao_conformidade(client, numero, salvou=False).json()["devolucao"]
    reaberta = client.patch(f"/api/ap/devolucoes/{devolucao['id']}/situacao", headers=token(client, "recepcionista"),
                            json={"situacao": "NOVA_AMOSTRA_RECEBIDA"})
    assert reaberta.status_code == 200, reaberta.text

    assert ocorrencias(client, numero)[-2:] == [("MACROSCOPIA", 2, "DISPENSADA"), ("MACROSCOPIA", 3, "PENDENTE")]
    item = fila(client)[numero]
    assert item["situacao"] == "PENDENTE" and item["status"] == "RECEBIDO"
    assert item["retorno"]["tipo"] == "ERRO" and item["retorno"]["rotulo"] == "Regularizado após devolução"
    caso = client.get(f"/api/ap/casos/{numero}", headers=token(client, "recepcionista")).json()
    assert "aguardando a Macroscopia" in eventos(caso, "FLUXO_REABERTO")[-1]["descricao"]


def test_devolucao_descarta_os_cassetes_e_a_nova_macro_recomeca_do_zero(client):
    numero = assumido(client)
    cabecalho = token(client, "macroscopia")
    cassetes = client.post("/api/ap/macroscopia/cassetes/por-amostra", headers=cabecalho, json={"numeroInterno": numero}).json()["cassetes"]
    assert [item["rotulo"] for item in cassetes] == ["A", "B"]
    client.put(REGISTRO, headers=cabecalho, json=formulario(numero))

    devolucao = nao_conformidade(client, numero, salvou=False).json()["devolucao"]
    caso = client.get(f"/api/ap/casos/{numero}", headers=token(client, "recepcionista")).json()
    assert all(raiz["filhos"] == [] for raiz in caso["materiais"])
    assert "Cassetes descartados: A, B." in eventos(caso, "DEVOLUCAO")[-1]["descricao"]
    banco = client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        removidos = conexao.execute(
            "SELECT COUNT(*) FROM audit_logs WHERE acao = 'MACROSCOPIA_CASSETE_REMOVIDO'"
        ).fetchone()[0]
        payloads = [linha[0] for linha in conexao.execute(
            "SELECT payload FROM ap_itens_material WHERE codigo IN (?, ?)", (cassetes[0]["codigo"], cassetes[1]["codigo"]))]
    assert removidos == 2 and all('"DEVOLVIDA_RECEPCAO"' in payload for payload in payloads)  # sem DELETE físico

    client.patch(f"/api/ap/devolucoes/{devolucao['id']}/situacao", headers=token(client, "recepcionista"),
                 json={"situacao": "NOVA_AMOSTRA_RECEBIDA"})
    client.post("/api/ap/macroscopia/chegadas", headers=cabecalho, json={"codigo": numero})
    bancada = client.get(REGISTRO, headers=cabecalho, params={"numero": numero}).json()
    assert bancada["registro"] is None and bancada["cassetes"] == []
    novos = client.post("/api/ap/macroscopia/cassetes/por-amostra", headers=cabecalho, json={"numeroInterno": numero}).json()["cassetes"]
    assert [item["rotulo"] for item in novos] == ["A", "B"]
    assert {item["codigo"] for item in novos}.isdisjoint({item["codigo"] for item in cassetes})
    assert registros_gravados(client, numero) == 1  # o rascunho antigo continua no banco


def test_cancelamento_mantem_os_cassetes_do_caso_cancelado(client):
    numero = assumido(client)
    cabecalho = token(client, "macroscopia")
    client.post("/api/ap/macroscopia/cassetes/por-amostra", headers=cabecalho, json={"numeroInterno": numero})
    nao_conformidade(client, numero, salvou=True, tipo="OUTROS", descricao="Peça trocada")
    caso = client.get(f"/api/ap/casos/{numero}", headers=token(client, "recepcionista")).json()
    assert sum(len(raiz["filhos"]) for raiz in caso["materiais"]) == 2


def test_cancelamento_depois_de_salvar_no_aghu(client):
    numero = assumido(client)
    resposta = nao_conformidade(client, numero, salvou=True, tipo="OUTROS", descricao="Peça trocada com outro paciente")
    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    assert corpo["desfecho"] == "CANCELAR_EXAME" and corpo["devolucao"] is None
    assert corpo["caso"]["status"] == "CANCELADO" and "nova solicitação" in corpo["caso"]["cancelamento"]["motivo"]
    assert ocorrencias(client, numero)[-1] == ("MACROSCOPIA", 2, "DISPENSADA")
    assert numero not in fila(client)
    auditoria = client.get("/api/ap/auditoria", headers=token(client, "admin")).json()
    registro = next(item for item in auditoria if item["acao"] == "MACROSCOPIA_NAO_CONFORMIDADE")
    assert registro["recurso"] == f"caso_ap:{numero}"


def test_validacoes_da_nao_conformidade(client):
    numero = assumido(client)
    assert nao_conformidade(client, numero, salvou=False, tipo="OUTROS").status_code == 422
    assert nao_conformidade(client, numero, salvou=False, tipo="SISCAN_INCORRETO").status_code == 422
    recusada = client.post(NC, headers=token(client, "recepcionista"), json={
        "numeroInterno": numero, "tipo": "OUTROS", "descricao": "x", "macroSalvaNoAghu": False,
    })
    assert recusada.status_code == 403
    assert ocorrencias(client, numero)[-1] == ("MACROSCOPIA", 2, "EM_ANDAMENTO")
    nao_conformidade(client, numero, salvou=False)
    assert nao_conformidade(client, numero, salvou=False).status_code == 409


def test_falha_na_auditoria_da_nao_conformidade_reverte_tudo(client, monkeypatch):
    numero = assumido(client)

    async def falhar(*args, **kwargs):
        raise RuntimeError("auditoria indisponível")

    with monkeypatch.context() as patch, pytest.raises(RuntimeError):
        patch.setattr("src.controllers.reception_controller.registrar_auditoria", falhar)
        nao_conformidade(client, numero, salvou=False)
    assert ocorrencias(client, numero)[-1] == ("MACROSCOPIA", 2, "EM_ANDAMENTO")
    assert numero in fila(client)


# --- Revisão da peça -------------------------------------------------------------------

def test_revisao_da_peca_volta_a_fila_com_selo_e_novo_registro(client):
    numero = na_microscopia(client)
    assert client.post(REVISAO, headers=token(client, "macroscopia"),
                       json={"numeroInterno": numero, "motivo": "Margem não avaliável"}).status_code == 403
    resposta = client.post(REVISAO, headers=token(client, "patologista"),
                           json={"numeroInterno": numero, "motivo": "Margem não avaliável"})
    assert resposta.status_code == 200, resposta.text
    assert ocorrencias(client, numero)[-2:] == [("MICROSCOPIA", 4, "DISPENSADA"), ("MACROSCOPIA", 5, "PENDENTE")]

    item = fila(client)[numero]
    assert item["retorno"]["tipo"] == "TECNICO" and item["retorno"]["rotulo"] == "Revisão da peça"
    assert "Margem não avaliável" in item["retorno"]["motivo"]

    cabecalho = token(client, "macroscopia")
    client.post("/api/ap/macroscopia/chegadas", headers=cabecalho, json={"codigo": numero})
    bancada = client.get(REGISTRO, headers=cabecalho, params={"numero": numero}).json()
    # Novo registro em branco; os cassetes anteriores continuam, e a letra segue o caso.
    assert bancada["editavel"] is True and bancada["registro"] is None
    assert [item["rotulo"] for item in bancada["cassetes"]] == ["A", "B"]
    novo = client.post("/api/ap/macroscopia/cassetes", headers=cabecalho, json={"numeroInterno": numero, "codigoAmostra": numero})
    assert novo.json()["cassetes"][-1]["rotulo"] == "C"
    antigo = bancada["cassetes"][0]
    alterado = client.put("/api/ap/macroscopia/cassetes", headers=cabecalho, json={
        "numeroInterno": numero, "codigo": antigo["codigo"], "rotulo": "A", "quantidadeFragmentos": 3,
    })
    assert alterado.status_code == 409

    caso = client.get(f"/api/ap/casos/{numero}", headers=cabecalho).json()
    assert len([item for item in caso["registros"] if item["etapa"] == "MACROSCOPIA"]) == 1
    assert eventos(caso, "RETORNO_ETAPA")[-1]["titulo"] == "Retorno para revisão da peça"


def test_revisao_exige_caso_na_microscopia_e_motivo(client):
    numero = assumido(client)
    cabecalho = token(client, "residente")
    assert client.post(REVISAO, headers=cabecalho, json={"numeroInterno": numero, "motivo": "x"}).status_code == 409
    assert client.post(REVISAO, headers=cabecalho, json={"numeroInterno": numero, "motivo": ""}).status_code == 400


def test_com_laudo_ja_registrado_a_nao_conformidade_so_cancela(client):
    """Revisão da peça: a macro já foi concluída (D1), então devolver a mesma solicitação não cabe (18/11)."""
    numero = na_microscopia(client)
    client.post(REVISAO, headers=token(client, "patologista"), json={"numeroInterno": numero, "motivo": "Rever margem"})
    client.post("/api/ap/macroscopia/chegadas", headers=token(client, "macroscopia"), json={"codigo": numero})
    devolver = nao_conformidade(client, numero, salvou=False)
    assert devolver.status_code == 422 and "só pode cancelar" in devolver.json()["detail"]
    assert nao_conformidade(client, numero, salvou=True).json()["desfecho"] == "CANCELAR_EXAME"
