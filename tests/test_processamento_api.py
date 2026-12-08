"""Testes de API do Processamento técnico: fila, chegada, lâminas por cassete e conclusão (M10)."""

import pytest

from tests.test_macroscopia_api import CASSETES, CONCLUSAO, clivado, eventos, formulario, ocorrencias, receber_hp
from tests.test_reception_api import entrada, token


FILA = "/api/ap/processamento/fila"
CHEGADA = "/api/ap/processamento/chegadas"
BANCADA = "/api/ap/processamento/bancada"
LAMINAS = "/api/ap/processamento/laminas"
SUGERIDAS = "/api/ap/processamento/laminas/sugeridas"
CONCLUIR = "/api/ap/processamento/conclusao"


def no_processamento(client, solicitacao_id: str = "7712340:HP") -> str:
    """HP com cassetes A (amostra 2) e B (amostra 3, com Giemsa), macroscopia concluída."""
    numero = clivado(client, solicitacao_id)
    cabecalho = token(client, "macroscopia")
    cassetes = client.get("/api/ap/macroscopia/registro", headers=cabecalho, params={"numero": numero}).json()["cassetes"]
    b = next(item for item in cassetes if item["rotulo"] == "B")
    resposta = client.put(CASSETES, headers=cabecalho, json={
        "numeroInterno": numero, "codigo": b["codigo"], "rotulo": "B", "quantidadeFragmentos": 1,
        "descricao": b["descricao"], "coloracoesEspeciais": ["GIEMSA"],
    })
    assert resposta.status_code == 200, resposta.text
    resposta = client.post(CONCLUSAO, headers=token(client, "residente"), json=formulario(numero))
    assert resposta.status_code == 200, resposta.text
    return numero


def assumido(client, solicitacao_id: str = "7712340:HP") -> str:
    numero = no_processamento(client, solicitacao_id)
    resposta = client.post(CHEGADA, headers=token(client, "processamento"), json={"codigo": numero})
    assert resposta.status_code == 200, resposta.text
    return numero


def bancada(client, numero: str) -> dict:
    resposta = client.get(BANCADA, headers=token(client, "processamento"), params={"numero": numero})
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


def rotulos(laminas: list[dict]) -> list[tuple[str, str]]:
    return [(item["rotulo"], item["coloracao"]) for item in laminas]


# --- Permissões ------------------------------------------------------------------------

def test_tecnico_de_processamento_acessa_e_outros_perfis_recebem_403(client):
    assert client.get(FILA, headers=token(client, "processamento")).status_code == 200
    for username in ("recepcionista", "macroscopia", "residente", "arquivo"):
        assert client.get(FILA, headers=token(client, username)).status_code == 403
    assert client.get(FILA).status_code in (401, 403)


def test_conclusao_exige_processamento_concluir(client):
    numero = assumido(client)
    client.post(SUGERIDAS, headers=token(client, "processamento"), json={"numeroInterno": numero})
    assert client.post(CONCLUIR, headers=token(client, "macroscopia"), json={"numeroInterno": numero}).status_code == 403


# --- Fila e chegada ----------------------------------------------------------------------

def test_caso_concluido_na_macroscopia_entra_na_fila_como_aguardando(client):
    numero = no_processamento(client)
    fila = client.get(FILA, headers=token(client, "processamento")).json()
    item = next(item for item in fila if item["numeroInterno"] == numero)
    assert item["situacao"] == "PENDENTE" and item["status"] == "EM_PROCESSAMENTO"


def test_fila_poe_urgente_no_topo(client):
    comum = no_processamento(client, "7712340:HP")
    urgente = receber_hp(client, "7712385:HP", urgente=True)
    # Segue o urgente até o Processamento pelo mesmo caminho do comum.
    client.post("/api/ap/macroscopia/chegadas", headers=token(client, "macroscopia"), json={"codigo": urgente})
    cabecalho = token(client, "macroscopia")
    for cassete in client.post(f"{CASSETES}/por-amostra", headers=cabecalho, json={"numeroInterno": urgente}).json()["cassetes"]:
        client.put(CASSETES, headers=cabecalho, json={"numeroInterno": urgente, "codigo": cassete["codigo"],
                                                      "rotulo": cassete["rotulo"], "quantidadeFragmentos": 1})
    registro = client.get("/api/ap/macroscopia/registro", headers=cabecalho, params={"numero": urgente}).json()
    resposta = client.post(CONCLUSAO, headers=token(client, "residente"), json={
        "numeroInterno": urgente, "versao": 0, "tipoMaterial": "Pele", "sobraEmFixador": False,
        "rotaProcessamento": "MANUAL",
        "descricoesAmostras": [{"codigoAmostra": a["codigoAmostra"], "texto": "Fragmento."} for a in registro["amostras"]],
    })
    assert resposta.status_code == 200, resposta.text
    fila = [item["numeroInterno"] for item in client.get(FILA, headers=token(client, "processamento")).json()]
    assert fila.index(urgente) < fila.index(comum)


def test_citopatologico_no_processamento_fica_fora_da_bancada(client):
    resposta = client.post("/api/ap/recebimentos", headers=token(client, "recepcionista"),
                           json=entrada("7712301:CG", "CG"))
    assert resposta.status_code == 201, resposta.text
    numero = resposta.json()["numeroInterno"]
    assert numero not in [item["numeroInterno"] for item in client.get(FILA, headers=token(client, "processamento")).json()]
    recusa = client.post(CHEGADA, headers=token(client, "processamento"), json={"codigo": numero})
    assert recusa.status_code == 409 and "CG" in recusa.json()["detail"]


def test_chegada_pelo_codigo_do_cassete_com_historico_e_auditoria(client):
    numero = no_processamento(client)
    resposta = client.post(CHEGADA, headers=token(client, "processamento"), json={"codigo": f"{numero}-C1"})
    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["registrada"] is True
    repetida = client.post(CHEGADA, headers=token(client, "processamento"), json={"codigo": numero}).json()
    assert repetida["registrada"] is False and repetida["assumidoPor"]["login"] == "processamento"
    caso = client.get(f"/api/ap/casos/{numero}", headers=token(client, "processamento")).json()
    recebidos = [item for item in eventos(caso, "ETAPA_RECEBIDA") if item["setor"] == "Processamento"]
    assert len(recebidos) == 1 and recebidos[0]["titulo"] == "Recebido no Processamento"
    assert ocorrencias(client, numero)[-1] == ("PROCESSAMENTO", 3, "EM_ANDAMENTO")
    auditoria = client.get("/api/ap/auditoria", headers=token(client, "admin")).json()
    assert any(item["acao"] == "PROCESSAMENTO_CHEGADA" for item in auditoria)


def test_chegada_de_caso_ainda_na_macroscopia_recebe_409(client):
    numero = clivado(client)
    resposta = client.post(CHEGADA, headers=token(client, "processamento"), json={"codigo": numero})
    assert resposta.status_code == 409 and "não está no Processamento" in resposta.json()["detail"]


# --- Lâminas -----------------------------------------------------------------------------

def test_bancada_mostra_dados_da_macro_e_so_edita_depois_de_assumir(client):
    numero = no_processamento(client)
    dados = bancada(client, numero)
    assert dados["editavel"] is False and dados["macroscopia"]["rotaProcessamento"] == "HISTOTECNICO"
    assert [item["rotulo"] for item in dados["cassetes"]] == ["A", "B"]
    assert dados["catalogoColoracoes"][0] == {"codigo": "HE", "nome": "H&E"}
    resposta = client.post(SUGERIDAS, headers=token(client, "processamento"), json={"numeroInterno": numero})
    assert resposta.status_code == 409 and "Assuma o caso" in resposta.json()["detail"]


def test_sugestao_gera_he_por_cassete_e_uma_por_coloracao_especial(client):
    numero = assumido(client)
    resposta = client.post(SUGERIDAS, headers=token(client, "processamento"), json={"numeroInterno": numero})
    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["criadas"] == 3
    assert rotulos(resposta.json()["laminas"]) == [("A.1", "HE"), ("B.1", "HE"), ("B.2", "GIEMSA")]
    repetida = client.post(SUGERIDAS, headers=token(client, "processamento"), json={"numeroInterno": numero}).json()
    assert repetida["criadas"] == 0 and len(repetida["laminas"]) == 3

    caso = client.get(f"/api/ap/casos/{numero}", headers=token(client, "processamento")).json()
    arvore = {
        cassete["rotulo"]: [(lamina["tipoItem"], lamina["rotulo"], lamina["coloracao"]) for lamina in cassete["filhos"]]
        for raiz in caso["materiais"] for cassete in raiz["filhos"]
    }
    assert arvore == {"A": [("LAMINA", "A.1", "HE")], "B": [("LAMINA", "B.1", "HE"), ("LAMINA", "B.2", "GIEMSA")]}
    assert all(item["codigo"].startswith(f"{numero}-L") for item in resposta.json()["laminas"])


def test_lamina_avulsa_remocao_logica_e_validacoes(client):
    numero = assumido(client)
    cabecalho = token(client, "processamento")
    a = next(item for item in bancada(client, numero)["cassetes"] if item["rotulo"] == "A")
    criada = client.post(LAMINAS, headers=cabecalho, json={"numeroInterno": numero, "codigoCassete": a["codigo"], "coloracao": "pas"})
    assert criada.status_code == 200, criada.text
    lamina = criada.json()["laminas"][0]
    assert (lamina["rotulo"], lamina["coloracao"]) == ("A.1", "PAS")

    removida = client.delete(LAMINAS, headers=cabecalho, params={"numero": numero, "codigo": lamina["codigo"]})
    assert removida.status_code == 200 and removida.json()["laminas"] == []
    nova = client.post(LAMINAS, headers=cabecalho, json={"numeroInterno": numero, "codigoCassete": a["codigo"], "coloracao": "HE"}).json()
    assert nova["laminas"][0]["rotulo"] == "A.2" and nova["laminas"][0]["codigo"] != lamina["codigo"]
    caso = client.get(f"/api/ap/casos/{numero}", headers=cabecalho).json()
    assert lamina["codigo"] not in str(caso["materiais"])

    invalida = client.post(LAMINAS, headers=cabecalho, json={"numeroInterno": numero, "codigoCassete": a["codigo"], "coloracao": "XYZ"})
    assert invalida.status_code == 422
    alheio = client.post(LAMINAS, headers=cabecalho, json={"numeroInterno": numero, "codigoCassete": "HP-9999/26-C1", "coloracao": "HE"})
    assert alheio.status_code == 422


# --- Conclusão ---------------------------------------------------------------------------

def test_conclusao_exige_lamina_em_todo_cassete(client):
    numero = assumido(client)
    a = next(item for item in bancada(client, numero)["cassetes"] if item["rotulo"] == "A")
    client.post(LAMINAS, headers=token(client, "processamento"), json={"numeroInterno": numero, "codigoCassete": a["codigo"], "coloracao": "HE"})
    resposta = client.post(CONCLUIR, headers=token(client, "processamento"), json={"numeroInterno": numero})
    assert resposta.status_code == 422 and resposta.json()["detail"] == "Gere ao menos uma lâmina do cassete B."
    assert ocorrencias(client, numero)[-1] == ("PROCESSAMENTO", 3, "EM_ANDAMENTO")


def test_conclusao_encaminha_a_microscopia_com_registro_historico_e_auditoria(client):
    numero = assumido(client)
    cabecalho = token(client, "processamento")
    client.post(SUGERIDAS, headers=cabecalho, json={"numeroInterno": numero})
    resposta = client.post(CONCLUIR, headers=cabecalho, json={"numeroInterno": numero})
    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    assert corpo["caso"]["etapaAtual"] == "MICROSCOPIA" and corpo["caso"]["status"] == "EM_MICROSCOPIA"
    assert corpo["editavel"] is False and corpo["ultimaConclusao"]["responsavelFim"]["login"] == "processamento"
    assert ocorrencias(client, numero)[-2:] == [("PROCESSAMENTO", 3, "CONCLUIDA"), ("MICROSCOPIA", 4, "PENDENTE")]

    caso = client.get(f"/api/ap/casos/{numero}", headers=token(client, "recepcionista")).json()
    registro = next(item for item in caso["registros"] if item["etapa"] == "PROCESSAMENTO")
    campos = {campo["rotulo"]: campo["valor"] for campo in registro["campos"]}
    assert campos["Lâminas"] == "3 lâminas · 2 cassetes"
    assert campos["Cassete B"] == "B.1 (H&E), B.2 (Giemsa)" and campos["Rota de processamento"] == "Histotécnico"
    assert len(eventos(caso, "PROCESSAMENTO_CONCLUIDO")) == 1
    assert numero not in [item["numeroInterno"] for item in client.get(FILA, headers=cabecalho).json()]
    auditoria = client.get("/api/ap/auditoria", headers=token(client, "admin")).json()
    assert any(item["acao"] == "PROCESSAMENTO_CONCLUIDO" and item["recurso"] == f"caso_ap:{numero}" for item in auditoria)

    # Depois da conclusão nada muda: lâminas e nova conclusão recebem 409.
    lamina = corpo["laminas"][0]
    assert client.delete(LAMINAS, headers=cabecalho, params={"numero": numero, "codigo": lamina["codigo"]}).status_code == 409
    assert client.post(SUGERIDAS, headers=cabecalho, json={"numeroInterno": numero}).status_code == 409
    assert client.post(CONCLUIR, headers=cabecalho, json={"numeroInterno": numero}).status_code == 409


def test_falha_na_auditoria_da_conclusao_reverte_tudo(client, monkeypatch):
    numero = assumido(client)
    client.post(SUGERIDAS, headers=token(client, "processamento"), json={"numeroInterno": numero})

    async def falhar(*args, **kwargs):
        raise RuntimeError("auditoria indisponível")

    with monkeypatch.context() as patch, pytest.raises(RuntimeError):
        patch.setattr("src.controllers.reception_controller.registrar_auditoria", falhar)
        client.post(CONCLUIR, headers=token(client, "processamento"), json={"numeroInterno": numero})
    assert ocorrencias(client, numero)[-1] == ("PROCESSAMENTO", 3, "EM_ANDAMENTO")
    dados = bancada(client, numero)
    assert dados["caso"]["status"] == "EM_PROCESSAMENTO" and dados["editavel"] is True


def test_bloco_legado_da_demo_aparece_na_bancada_e_conclui(demo_client):
    """HP-0008/26 tem um "Bloco A" anterior ao M5, sem fragmentos nem colorações."""
    cabecalho = token(demo_client, "processamento")
    corpo = demo_client.get(BANCADA, headers=cabecalho, params={"numero": "HP-0008/26"}).json()
    [cassete] = corpo["cassetes"]
    assert cassete["rotulo"] == "A" and cassete["coloracoesEspeciais"] == [] and cassete["fragmentosVarios"] is False
    sugeridas = demo_client.post(SUGERIDAS, headers=cabecalho, json={"numeroInterno": "HP-0008/26"})
    assert sugeridas.status_code == 200, sugeridas.text
    assert rotulos(sugeridas.json()["laminas"]) == [("A.1", "HE")]
    concluida = demo_client.post(CONCLUIR, headers=cabecalho, json={"numeroInterno": "HP-0008/26"})
    assert concluida.status_code == 200 and concluida.json()["caso"]["status"] == "EM_MICROSCOPIA"
