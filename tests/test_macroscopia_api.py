"""Testes de API da base de etapas (`caso_etapa`), permissões, fila e chegada da Macroscopia."""

import importlib.util
import sqlite3
from pathlib import Path

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from src.main import app
from tests.test_reception_api import criar_grupo_revisao, receber, token


FILA = "/api/ap/macroscopia/fila"
CHEGADA = "/api/ap/macroscopia/chegadas"


def receber_hp(client, solicitacao_id: str, urgente: bool = False) -> str:
    """Recebe um grupo HP fictício e retorna o número interno gerado."""
    resposta = client.post(
        "/api/ap/recebimentos",
        headers=token(client, "recepcionista"),
        json={"solicitacaoId": solicitacao_id, "tipoExame": "HP", "urgente": urgente, "procedimento": "Biópsia"},
    )
    assert resposta.status_code == 201, resposta.text
    return resposta.json()["numeroInterno"]


def ocorrencias(client, numero: str) -> list[tuple[str, int, str]]:
    """Lê as ocorrências gravadas direto na tabela, sem passar pela API."""
    banco = client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        return conexao.execute(
            "SELECT etapa, sequencia, status FROM ap_casos_etapa WHERE caso_numero = ? ORDER BY sequencia",
            (numero,),
        ).fetchall()


def eventos(caso: dict, evento: str) -> list[dict]:
    """Filtra os eventos de um tipo na linha do tempo do caso."""
    return [item for item in caso["historico"] if item["evento"] == evento]


# --- 1. Base de etapas -------------------------------------------------------------

def test_recebimento_hp_cria_recepcao_concluida_e_macroscopia_pendente(client):
    caso = receber(client)
    assert ocorrencias(client, caso["numeroInterno"]) == [("RECEPCAO", 1, "CONCLUIDA"), ("MACROSCOPIA", 2, "PENDENTE")]
    assert [(etapa["etapa"], etapa["status"]) for etapa in caso["etapas"]] == [
        ("RECEPCAO", "CONCLUIDA"), ("MACROSCOPIA", "PENDENTE"),
    ]
    assert caso["etapas"][0]["responsavelInicio"]["login"] == "recepcionista"


def test_recebimento_revisao_vai_para_microscopia_sem_macroscopia(client):
    origem = receber(client)
    grupo = criar_grupo_revisao(client, "7719001", origem["solicitacao"]["prontuario"])
    resposta = client.post(
        "/api/ap/recebimentos",
        headers=token(client, "recepcionista"),
        json={"solicitacaoId": grupo, "tipoExame": "REVISAO", "urgente": False,
              "casoOrigemNumero": origem["numeroInterno"], "tipoDerivacao": "REVISAO"},
    )
    assert resposta.status_code == 201, resposta.text
    assert ocorrencias(client, resposta.json()["numeroInterno"]) == [
        ("RECEPCAO", 1, "CONCLUIDA"), ("MICROSCOPIA", 2, "PENDENTE"),
    ]


def test_falha_na_auditoria_do_recebimento_nao_deixa_ocorrencia_orfa(client, monkeypatch):
    async def falhar(*args, **kwargs):
        raise RuntimeError("auditoria indisponível")

    monkeypatch.setattr("src.controllers.reception_controller.registrar_auditoria", falhar)
    with pytest.raises(RuntimeError):
        client.post("/api/ap/recebimentos", headers=token(client, "recepcionista"),
                    json={"solicitacaoId": "7712301:HP", "tipoExame": "HP", "urgente": False, "procedimento": "Biópsia"})
    banco = client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        assert conexao.execute("SELECT COUNT(*) FROM ap_casos_etapa").fetchone() == (0,)


def test_carga_demo_tem_etapas_na_tabela_e_no_detalhe(demo_client):
    assert ocorrencias(demo_client, "HP-0010/26") == [("RECEPCAO", 1, "CONCLUIDA"), ("MACROSCOPIA", 2, "PENDENTE")]
    detalhe = demo_client.get("/api/ap/casos/HP-0010/26", headers=token(demo_client, "macroscopia")).json()
    assert [etapa["etapa"] for etapa in detalhe["etapas"]] == ["RECEPCAO", "MACROSCOPIA"]


def _carregar_migracao():
    caminho = Path(__file__).resolve().parents[1] / "alembic/versions/7c3e1a9d5b20_add_case_stage_tracking.py"
    especificacao = importlib.util.spec_from_file_location("migracao_caso_etapa", caminho)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def test_backfill_da_migracao_e_idempotente_e_infere_etapa_sem_array(demo_client):
    banco = demo_client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        conexao.execute("DELETE FROM ap_casos_etapa")
        # Simula caso antigo sem o array `etapas` no payload.
        payload = conexao.execute("SELECT payload FROM ap_casos WHERE numero_interno = 'HP-0010/26'").fetchone()[0]
        assert '"etapas"' not in payload
    motor = sa.create_engine(f"sqlite:///{banco}")
    migracao = _carregar_migracao()
    with motor.begin() as conexao:
        criadas = migracao.backfill(conexao)
    with motor.begin() as conexao:
        assert migracao.backfill(conexao) == 0
    assert criadas > 0
    assert ocorrencias(demo_client, "HP-0010/26") == [("RECEPCAO", 1, "CONCLUIDA"), ("MACROSCOPIA", 2, "PENDENTE")]
    assert ocorrencias(demo_client, "HP-0009/26") == [("RECEPCAO", 1, "CONCLUIDA"), ("MACROSCOPIA", 2, "EM_ANDAMENTO")]
    # Caso interrompido guarda onde parou, mas sem ocorrência ativa (não entra em fila).
    assert ocorrencias(demo_client, "CG-0003/26") == [("RECEPCAO", 1, "CONCLUIDA"), ("PROCESSAMENTO", 2, "DISPENSADA")]
    assert ocorrencias(demo_client, "HP-0011/26") == [("RECEPCAO", 1, "CONCLUIDA"), ("MACROSCOPIA", 2, "DISPENSADA")]


def test_carga_demo_nao_deixa_ocorrencia_ativa_em_caso_devolvido_ou_cancelado(demo_client):
    for numero in ("HP-0011/26", "CG-0003/26"):
        status = [situacao for _, _, situacao in ocorrencias(demo_client, numero)]
        assert "PENDENTE" not in status and "EM_ANDAMENTO" not in status


def test_inicializacao_sincroniza_casos_sem_ocorrencias(tmp_path, monkeypatch):
    dsn = f"sqlite+aiosqlite:///{(tmp_path / 'legado.db').as_posix()}"
    monkeypatch.setenv("APP_DB_URL", dsn)
    monkeypatch.setenv("SQLITE_DSN", dsn)
    monkeypatch.setattr("src.config.settings.AP_REQUEST_FIXTURE", "demo")
    with TestClient(app):
        pass
    with sqlite3.connect(tmp_path / "legado.db") as conexao:
        conexao.execute("DELETE FROM ap_casos_etapa WHERE caso_numero = 'HP-0010/26'")
    with TestClient(app) as cliente:
        assert ocorrencias(cliente, "HP-0010/26") == [("RECEPCAO", 1, "CONCLUIDA"), ("MACROSCOPIA", 2, "PENDENTE")]


# --- 2. Permissões -----------------------------------------------------------------

@pytest.mark.parametrize("username", ["macroscopia", "residente", "patologista"])
def test_perfis_da_macroscopia_acessam_a_fila(client, username):
    assert client.get(FILA, headers=token(client, username)).status_code == 200


@pytest.mark.parametrize("username", ["recepcionista", "processamento", "admin", "arquivo"])
def test_perfis_sem_concessao_recebem_403(client, username):
    numero = receber(client)["numeroInterno"]
    cabecalho = token(client, username)
    assert client.get(FILA, headers=cabecalho).status_code == 403
    assert client.post(CHEGADA, headers=cabecalho, json={"codigo": numero}).status_code == 403
    assert ocorrencias(client, numero)[-1][2] == "PENDENTE"


def test_rotas_da_macroscopia_exigem_token(client):
    assert client.get(FILA).status_code == 401
    assert client.post(CHEGADA, json={"codigo": "HP-0001/26"}).status_code == 401


# --- 3. Fila -------------------------------------------------------------------------

def test_fila_poe_urgente_no_topo_e_desempata_pela_data_de_solicitacao(client):
    mais_recente = receber_hp(client, "7712340:HP")  # solicitado às 15h53
    mais_antigo = receber_hp(client, "7712301:HP")   # solicitado às 11h53, recebido depois
    urgente = receber_hp(client, "7712385:HP", urgente=True)
    fila = client.get(FILA, headers=token(client, "macroscopia")).json()
    assert [item["numeroInterno"] for item in fila] == [urgente, mais_antigo, mais_recente]
    assert fila[0]["urgente"] is True and fila[0]["situacao"] == "PENDENTE"
    assert fila[1]["codigoSolicitacao"] == "7712301"
    assert fila[2]["quantidadeAmostras"] == 2


def test_fila_da_demo_exclui_devolvido_e_filtra_por_situacao(demo_client):
    cabecalho = token(demo_client, "macroscopia")
    todas = [item["numeroInterno"] for item in demo_client.get(FILA, headers=cabecalho).json()]
    assert todas == ["HP-0009/26", "HP-0010/26"]  # HP-0011/26 está DEVOLVIDO
    pendentes = demo_client.get(FILA, headers=cabecalho, params={"situacao": "PENDENTE"}).json()
    assert [item["numeroInterno"] for item in pendentes] == ["HP-0010/26"]
    andamento = demo_client.get(FILA, headers=cabecalho, params={"situacao": "EM_ANDAMENTO"}).json()
    assert [item["numeroInterno"] for item in andamento] == ["HP-0009/26"]
    assert demo_client.get(FILA, headers=cabecalho, params={"situacao": "X"}).status_code == 400


# --- 4. Chegada ----------------------------------------------------------------------

def test_chegada_pelo_numero_interno_assume_caso_com_historico_e_auditoria(client):
    numero = receber(client)["numeroInterno"]
    resposta = client.post(CHEGADA, headers=token(client, "macroscopia"), json={"codigo": numero.lower()})
    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    assert corpo["registrada"] is True
    assert corpo["ocorrencia"]["status"] == "EM_ANDAMENTO"
    assert corpo["assumidoPor"]["login"] == "macroscopia"
    assert corpo["caso"]["status"] == "EM_MACROSCOPIA"
    assert len(eventos(corpo["caso"], "ETAPA_RECEBIDA")) == 1
    assert ocorrencias(client, numero)[-1] == ("MACROSCOPIA", 2, "EM_ANDAMENTO")
    auditoria = client.get("/api/ap/auditoria", headers=token(client, "admin")).json()
    registro = next(item for item in auditoria if item["acao"] == "MACROSCOPIA_CHEGADA")
    assert registro["recurso"] == f"caso_ap:{numero}"
    assert registro["usuario"]["login"] == "macroscopia"


def test_chegada_repetida_nao_duplica_evento_e_informa_quem_assumiu(client):
    numero = receber(client)["numeroInterno"]
    assert client.post(CHEGADA, headers=token(client, "macroscopia"), json={"codigo": numero}).json()["registrada"]
    for username in ("macroscopia", "residente"):
        corpo = client.post(CHEGADA, headers=token(client, username), json={"codigo": numero}).json()
        assert corpo["registrada"] is False
        assert corpo["assumidoPor"]["login"] == "macroscopia"
    caso = client.get(f"/api/ap/casos/{numero}", headers=token(client, "macroscopia")).json()
    assert len(eventos(caso, "ETAPA_RECEBIDA")) == 1


@pytest.mark.parametrize("leitura", ["7712390001", "7712390-1", "7712390:HP", "{numero}-F2"])
def test_chegada_por_etiqueta_aghu_e_item_material(client, leitura):
    numero = receber_hp(client, "7712390:HP")
    resposta = client.post(CHEGADA, headers=token(client, "macroscopia"), json={"codigo": leitura.format(numero=numero)})
    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["caso"]["numeroInterno"] == numero


def test_etiqueta_de_solicitacao_com_hp_e_cg_escolhe_o_caso_da_macroscopia(client):
    cg = receber(client, "7712301:CG", "CG")["numeroInterno"]
    hp = receber_hp(client, "7712301:HP")
    resposta = client.post(CHEGADA, headers=token(client, "macroscopia"), json={"codigo": "7712301002"})
    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["caso"]["numeroInterno"] == hp != cg


def test_chegada_recusa_devolvido_fora_da_etapa_e_codigo_inexistente(demo_client):
    cabecalho = token(demo_client, "macroscopia")
    devolvido = demo_client.post(CHEGADA, headers=cabecalho, json={"codigo": "HP-0011/26"})
    assert devolvido.status_code == 409 and "Devolvido" in devolvido.json()["detail"]
    fora = demo_client.post(CHEGADA, headers=cabecalho, json={"codigo": "HP-0008/26"})
    assert fora.status_code == 409 and "Processamento técnico" in fora.json()["detail"]
    inexistente = demo_client.post(CHEGADA, headers=cabecalho, json={"codigo": "9999999"})
    assert inexistente.status_code == 404
    assert demo_client.post(CHEGADA, headers=cabecalho, json={"codigo": ""}).status_code == 400


def test_falha_na_auditoria_da_chegada_reverte_ocorrencia_e_status(client, monkeypatch):
    numero = receber(client)["numeroInterno"]

    async def falhar(*args, **kwargs):
        raise RuntimeError("auditoria indisponível")

    cabecalho = token(client, "macroscopia")
    with monkeypatch.context() as patch, pytest.raises(RuntimeError):
        patch.setattr("src.controllers.reception_controller.registrar_auditoria", falhar)
        client.post(CHEGADA, headers=cabecalho, json={"codigo": numero})
    assert ocorrencias(client, numero)[-1] == ("MACROSCOPIA", 2, "PENDENTE")
    caso = client.get(f"/api/ap/casos/{numero}", headers=token(client, "macroscopia")).json()
    assert caso["status"] == "RECEBIDO"
    assert eventos(caso, "ETAPA_RECEBIDA") == []


def test_fila_com_200_casos_usa_consulta_unica_sem_carregar_caso_a_caso(client):
    """Tarefa 3.1: a fila não monta o agregado completo de cada caso (sem N+1)."""
    import json as _json

    banco = client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        for indice in range(200):
            grupo = f"88{indice:05d}:HP"
            solicitacao = {"id": grupo, "codigoSolicitacao": grupo[:7], "tipoExameSugerido": "HP",
                           "situacaoRecepcao": "RECEBIDA", "dataSolicitacao": f"2026-01-01T{indice % 24:02d}:00:00",
                           "nomePaciente": "PACIENTE FICTICIO", "prontuario": str(indice),
                           "amostras": [{"numeroAmostra": "1"}]}
            numero = f"HP-{9000 + indice}/26"
            caso = {"numeroInterno": numero, "urgente": indice % 50 == 0, "quantidade": 1,
                    "procedimento": "Biópsia", "etapaAtual": "MACROSCOPIA", "dataEntradaSap": "2026-01-02T00:00:00"}
            conexao.execute(
                "INSERT INTO ap_solicitacoes (id, codigo_solicitacao, tipo_exame, situacao_recepcao, data_solicitacao, payload) "
                "VALUES (?, ?, 'HP', 'RECEBIDA', ?, ?)", (grupo, grupo[:7], solicitacao["dataSolicitacao"], _json.dumps(solicitacao)))
            conexao.execute(
                "INSERT INTO ap_casos (numero_interno, solicitacao_id, tipo_exame, status, data_entrada, payload) "
                "VALUES (?, ?, 'HP', 'RECEBIDO', '2026-01-02T00:00:00', ?)", (numero, grupo, _json.dumps(caso)))
            conexao.execute(
                "INSERT INTO ap_casos_etapa (caso_numero, etapa, sequencia, status, origem_execucao, criado_em) "
                "VALUES (?, 'MACROSCOPIA', 2, 'PENDENTE', 'INTERNA', '2026-01-02T00:00:00')", (numero,))

    consultas: list[str] = []
    motor = client.app.state.app_db.engine.sync_engine

    def contar(conn, cursor, statement, parameters, context, executemany):
        consultas.append(statement)

    cabecalho = token(client, "macroscopia")
    sa.event.listen(motor, "before_cursor_execute", contar)
    try:
        resposta = client.get(FILA, headers=cabecalho)
    finally:
        sa.event.remove(motor, "before_cursor_execute", contar)
    assert resposta.status_code == 200
    fila = resposta.json()
    assert len(fila) == 200
    assert all(item["urgente"] for item in fila[:4]) and not fila[4]["urgente"]
    assert [item["dataSolicitacao"] for item in fila[4:]] == sorted(item["dataSolicitacao"] for item in fila[4:])
    consultas_da_fila = [sql for sql in consultas if "ap_casos_etapa" in sql]
    assert len(consultas_da_fila) == 1
    # Autorização (usuário/perfis) + fila; nada proporcional ao número de casos.
    assert len(consultas) < 10, consultas


# --- 5. Registro da macroscopia (M4, change add-macroscopy-record) --------------------

REGISTRO = "/api/ap/macroscopia/registro"
CONCLUSAO = "/api/ap/macroscopia/conclusao"


def assumido(client, solicitacao_id: str = "7712340:HP") -> str:
    """Recebe um HP e assume na bancada; 7712340:HP tem as amostras 2 e 3."""
    numero = receber_hp(client, solicitacao_id)
    resposta = client.post(CHEGADA, headers=token(client, "macroscopia"), json={"codigo": numero})
    assert resposta.status_code == 200, resposta.text
    return numero


CASSETES = "/api/ap/macroscopia/cassetes"


def clivado(client, solicitacao_id: str = "7712340:HP") -> str:
    """Caso assumido com um cassete de 1 fragmento por amostra, pronto para concluir (M5)."""
    numero = assumido(client, solicitacao_id)
    cabecalho = token(client, "macroscopia")
    cassetes = client.post(f"{CASSETES}/por-amostra", headers=cabecalho, json={"numeroInterno": numero}).json()["cassetes"]
    for cassete in cassetes:
        resposta = client.put(CASSETES, headers=cabecalho, json={
            "numeroInterno": numero, "codigo": cassete["codigo"], "rotulo": cassete["rotulo"],
            "quantidadeFragmentos": 1, "descricao": cassete["descricao"],
        })
        assert resposta.status_code == 200, resposta.text
    return numero


def formulario(numero: str, versao: int = 0, **extra) -> dict:
    """Formulário completo para as amostras 2 e 3 de 7712340:HP (itens `numero` e `numero-F2`)."""
    base = {
        "numeroInterno": numero,
        "versao": versao,
        "tipoMaterial": "Pele",
        "descricoesAmostras": [
            {"codigoAmostra": numero, "texto": "Fragmento elipsoide de pele medindo 1,0 x 0,5 cm."},
            {"codigoAmostra": f"{numero}-F2", "texto": "Dois fragmentos irregulares, pardacentos."},
        ],
        "sobraEmFixador": False,
        "rotaProcessamento": "HISTOTECNICO",
    }
    base.update(extra)
    return base


def test_registro_mostra_um_bloco_por_amostra_com_descricao_do_aghu(client):
    numero = assumido(client)
    corpo = client.get(REGISTRO, headers=token(client, "macroscopia"), params={"numero": numero}).json()
    assert [amostra["numeroAmostra"] for amostra in corpo["amostras"]] == ["2", "3"]
    # A descrição é indexada pelo código do item da amostra, futuro pai dos cassetes.
    assert [amostra["codigoAmostra"] for amostra in corpo["amostras"]] == [numero, f"{numero}-F2"]
    assert all("descricaoMaterial" in amostra for amostra in corpo["amostras"])
    assert corpo["registro"] is None and corpo["editavel"] is True


def test_rascunho_incompleto_e_aceito_e_retomado_por_outro_profissional(client):
    numero = assumido(client)
    rascunho = client.put(REGISTRO, headers=token(client, "macroscopia"),
                          json={"numeroInterno": numero, "versao": 0, "tipoMaterial": "Pele"})
    assert rascunho.status_code == 200, rascunho.text
    assert rascunho.json()["versao"] == 1 and rascunho.json()["situacao"] == "RASCUNHO"
    retomado = client.get(REGISTRO, headers=token(client, "residente"), params={"numero": numero}).json()
    assert retomado["registro"]["tipoMaterial"] == "Pele"
    assert [item["texto"] for item in retomado["registro"]["descricoesAmostras"]] == ["", ""]
    segunda = client.put(REGISTRO, headers=token(client, "residente"), json=formulario(numero, versao=1))
    assert segunda.status_code == 200 and segunda.json()["versao"] == 2
    assert segunda.json()["responsavel"]["login"] == "residente"


def test_versao_desatualizada_recebe_409_sem_perder_a_gravacao_do_outro(client):
    numero = assumido(client)
    client.put(REGISTRO, headers=token(client, "macroscopia"), json=formulario(numero, versao=0))
    client.put(REGISTRO, headers=token(client, "residente"), json=formulario(numero, versao=1, tipoMaterial="Pele – dorso"))
    conflito = client.put(REGISTRO, headers=token(client, "macroscopia"), json=formulario(numero, versao=1, tipoMaterial="Outro"))
    assert conflito.status_code == 409
    assert "Médico Residente" in conflito.json()["detail"]
    atual = client.get(REGISTRO, headers=token(client, "macroscopia"), params={"numero": numero}).json()["registro"]
    assert atual["tipoMaterial"] == "Pele – dorso" and atual["versao"] == 2


def test_registro_exige_caso_assumido_e_amostra_do_caso(client):
    numero = receber_hp(client, "7712340:HP")
    pendente = client.put(REGISTRO, headers=token(client, "macroscopia"), json=formulario(numero))
    assert pendente.status_code == 409 and "Assuma o caso" in pendente.json()["detail"]
    client.post(CHEGADA, headers=token(client, "macroscopia"), json={"codigo": numero})
    estranha = client.put(REGISTRO, headers=token(client, "macroscopia"), json=formulario(
        numero, descricoesAmostras=[{"codigoAmostra": "HP-9999/26", "texto": "x"}]))
    assert estranha.status_code == 422 and "HP-9999/26 não pertence" in estranha.json()["detail"]


def test_conclusao_indica_amostra_sem_descricao_e_mantem_caso_na_macroscopia(client):
    numero = assumido(client)
    incompleto = formulario(numero, descricoesAmostras=[{"codigoAmostra": numero, "texto": "Descrita."}])
    resposta = client.post(CONCLUSAO, headers=token(client, "macroscopia"), json=incompleto)
    assert resposta.status_code == 422
    assert "Descreva a amostra 3" in resposta.json()["detail"]
    sem_rota = client.post(CONCLUSAO, headers=token(client, "macroscopia"), json=formulario(numero, rotaProcessamento=None))
    assert sem_rota.status_code == 422 and "rota de processamento" in sem_rota.json()["detail"]
    assert ocorrencias(client, numero)[-1] == ("MACROSCOPIA", 2, "EM_ANDAMENTO")


def test_conclusao_grava_laudo_encaminha_ao_processamento_e_audita(client):
    numero = clivado(client)
    resposta = client.post(CONCLUSAO, headers=token(client, "residente"), json=formulario(numero))
    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    laudo = corpo["registro"]["descricaoMacroscopica"]
    assert laudo.startswith(f"{numero}\n\nAmostra 2")
    assert "Fragmento elipsoide" in laudo and "Amostra 3" in laudo
    assert corpo["registro"]["situacao"] == "CONCLUIDO" and corpo["editavel"] is False
    assert corpo["caso"]["etapaAtual"] == "PROCESSAMENTO" and corpo["caso"]["status"] == "EM_PROCESSAMENTO"
    assert ocorrencias(client, numero) == [
        ("RECEPCAO", 1, "CONCLUIDA"), ("MACROSCOPIA", 2, "CONCLUIDA"), ("PROCESSAMENTO", 3, "PENDENTE"),
    ]
    caso = client.get(f"/api/ap/casos/{numero}", headers=token(client, "recepcionista")).json()
    assert len(eventos(caso, "MACROSCOPIA_CONCLUIDA")) == 1
    registro = next(item for item in caso["registros"] if item["etapa"] == "MACROSCOPIA")
    assert registro["texto"] == laudo and registro["responsavel"]["login"] == "residente"
    assert any(campo["rotulo"].startswith("Amostra 3") for campo in registro["campos"])
    fila = client.get(FILA, headers=token(client, "macroscopia")).json()
    assert numero not in [item["numeroInterno"] for item in fila]
    auditoria = client.get("/api/ap/auditoria", headers=token(client, "admin")).json()
    assert any(item["acao"] == "MACROSCOPIA_CONCLUIDA" and item["recurso"] == f"caso_ap:{numero}" for item in auditoria)


def test_texto_ajustado_pelo_responsavel_e_gravado_como_confirmado(client):
    numero = clivado(client)
    texto = f"{numero}\n\nTexto revisado pelo staff antes de copiar para o AGHU."
    corpo = client.post(CONCLUSAO, headers=token(client, "patologista"), json=formulario(numero, textoLaudo=texto)).json()
    assert corpo["registro"]["descricaoMacroscopica"] == texto


def test_registro_concluido_e_imutavel_e_continua_legivel(client):
    numero = clivado(client)
    client.post(CONCLUSAO, headers=token(client, "macroscopia"), json=formulario(numero))
    nova = client.put(REGISTRO, headers=token(client, "macroscopia"), json=formulario(numero, versao=1))
    assert nova.status_code == 409 and "já foi concluída" in nova.json()["detail"]
    de_novo = client.post(CONCLUSAO, headers=token(client, "macroscopia"), json=formulario(numero, versao=1))
    assert de_novo.status_code == 409
    leitura = client.get(REGISTRO, headers=token(client, "macroscopia"), params={"numero": numero}).json()
    assert leitura["registro"]["situacao"] == "CONCLUIDO" and leitura["editavel"] is False


def test_permissoes_do_registro(client):
    numero = assumido(client)
    assert client.get(REGISTRO, headers=token(client, "recepcionista"), params={"numero": numero}).status_code == 403
    assert client.put(REGISTRO, headers=token(client, "admin"), json=formulario(numero)).status_code == 403
    assert client.post(CONCLUSAO, headers=token(client, "processamento"), json=formulario(numero)).status_code == 403
    assert client.get(REGISTRO, params={"numero": numero}).status_code == 401
    assert client.get(REGISTRO, headers=token(client, "macroscopia"), params={"numero": "HP-9999/26"}).status_code == 404


def test_falha_na_auditoria_da_conclusao_reverte_tudo(client, monkeypatch):
    numero = clivado(client)
    cabecalho = token(client, "macroscopia")

    async def falhar(*args, **kwargs):
        raise RuntimeError("auditoria indisponível")

    with monkeypatch.context() as patch, pytest.raises(RuntimeError):
        patch.setattr("src.controllers.reception_controller.registrar_auditoria", falhar)
        client.post(CONCLUSAO, headers=cabecalho, json=formulario(numero))
    assert ocorrencias(client, numero) == [("RECEPCAO", 1, "CONCLUIDA"), ("MACROSCOPIA", 2, "EM_ANDAMENTO")]
    leitura = client.get(REGISTRO, headers=cabecalho, params={"numero": numero}).json()
    assert leitura["registro"] is None and leitura["caso"]["etapaAtual"] == "MACROSCOPIA"


def test_registros_das_fixtures_continuam_no_detalhe(demo_client):
    caso = demo_client.get("/api/ap/casos/HP-0001/26", headers=token(demo_client, "macroscopia")).json()
    assert any(item["etapa"] == "MACROSCOPIA" for item in caso["registros"])


def test_registro_projetado_nao_duplica_quando_a_recepcao_salva_o_caso(client):
    numero = clivado(client)
    client.post(CONCLUSAO, headers=token(client, "macroscopia"), json=formulario(numero))
    cancelamento = client.post("/api/ap/casos/cancelamento", headers=token(client, "admin"),
                               json={"numeroInterno": numero, "motivo": "Cancelado para teste de projeção."})
    assert cancelamento.status_code == 200, cancelamento.text
    caso = client.get(f"/api/ap/casos/{numero}", headers=token(client, "admin")).json()
    assert len([item for item in caso["registros"] if item["etapa"] == "MACROSCOPIA"]) == 1
    banco = client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        payload = conexao.execute("SELECT payload FROM ap_casos WHERE numero_interno = ?", (numero,)).fetchone()[0]
    assert "registroMacroscopiaId" not in payload


def test_bancada_da_demo_usa_numero_e_descricao_da_amostra_no_aghu(demo_client):
    """Regressão da conferência visual: o rótulo do item material não pode virar número da amostra."""
    corpo = demo_client.get(REGISTRO, headers=token(demo_client, "macroscopia"), params={"numero": "HP-0009/26"}).json()
    assert corpo["amostras"] == [
        {"codigoAmostra": "HP-0009/26", "numeroAmostra": "1", "descricaoMaterial": "BIÓPSIA GÁSTRICA – CORPO"}
    ]


# --- 6. Clivagem em cassetes (M5, change add-macroscopy-grossing-materials) ------------


def novo_cassete(client, numero: str, codigo_amostra: str, **campos):
    return client.post(CASSETES, headers=token(client, "macroscopia"),
                       json={"numeroInterno": numero, "codigoAmostra": codigo_amostra, **campos})


def alterar(client, numero: str, cassete: dict, **campos):
    corpo = {"numeroInterno": numero, "codigo": cassete["codigo"], "rotulo": cassete["rotulo"],
             "quantidadeFragmentos": cassete.get("quantidadeFragmentos"),
             "fragmentosVarios": cassete.get("fragmentosVarios", False),
             "descricao": cassete.get("descricao"), "coloracoesEspeciais": cassete.get("coloracoesEspeciais", [])}
    corpo.update(campos)
    return client.put(CASSETES, headers=token(client, "macroscopia"), json=corpo)


def rotulos_por_amostra(cassetes: list[dict]) -> dict[str, list[str]]:
    agrupados: dict[str, list[str]] = {}
    for item in cassetes:
        agrupados.setdefault(item["codigoAmostra"], []).append(item["rotulo"])
    return agrupados


def test_letras_seguem_o_caso_inteiro_e_a_arvore_mostra_cassetes_sob_a_amostra(client):
    numero = assumido(client)
    amostra_1, amostra_2 = numero, f"{numero}-F2"
    novo_cassete(client, numero, amostra_1, quantidadeFragmentos=2)
    novo_cassete(client, numero, amostra_1, quantidadeFragmentos=1)
    resposta = novo_cassete(client, numero, amostra_2, fragmentosVarios=True)
    assert resposta.status_code == 200, resposta.text
    assert rotulos_por_amostra(resposta.json()["cassetes"]) == {amostra_1: ["A", "B"], amostra_2: ["C"]}

    caso = client.get(f"/api/ap/casos/{numero}", headers=token(client, "macroscopia")).json()
    arvore = {raiz["codigo"]: [(filho["tipoItem"], filho["rotulo"]) for filho in raiz["filhos"]] for raiz in caso["materiais"]}
    assert arvore == {amostra_1: [("BLOCO", "A"), ("BLOCO", "B")], amostra_2: [("BLOCO", "C")]}
    # Código interno opaco e único, sem dado pessoal; o rótulo é o que o SAP usa.
    assert all(item["codigo"].startswith(f"{numero}-C") for item in resposta.json()["cassetes"])


def test_primeiro_cassete_herda_a_descricao_da_amostra_do_aghu(client):
    numero = assumido(client)
    cassete = novo_cassete(client, numero, numero).json()["cassetes"][0]
    amostra = client.get(REGISTRO, headers=token(client, "macroscopia"), params={"numero": numero}).json()["amostras"][0]
    assert cassete["descricao"] == (amostra["descricaoMaterial"] or None)
    segundo = novo_cassete(client, numero, numero).json()["cassetes"][1]
    assert segundo["descricao"] is None


def test_subdivisao_rotulo_unico_e_letra_de_uma_so_amostra(client):
    numero = assumido(client)
    novo_cassete(client, numero, numero)
    b = novo_cassete(client, numero, numero).json()["cassetes"][1]
    assert b["rotulo"] == "B"
    assert alterar(client, numero, b, rotulo="b1").status_code == 200  # normaliza para B1
    for rotulo in ("B2", "B3"):
        assert novo_cassete(client, numero, numero, rotulo=rotulo).status_code == 200
    cassetes = client.get(REGISTRO, headers=token(client, "macroscopia"), params={"numero": numero}).json()["cassetes"]
    assert [item["rotulo"] for item in cassetes] == ["A", "B1", "B2", "B3"]

    repetido = novo_cassete(client, numero, numero, rotulo="B2")
    assert repetido.status_code == 422 and "já existe" in repetido.json()["detail"]
    sem_numero = novo_cassete(client, numero, numero, rotulo="B")
    assert sem_numero.status_code == 422 and "subdividido" in sem_numero.json()["detail"]
    outra_amostra = novo_cassete(client, numero, f"{numero}-F2", rotulo="B4")
    assert outra_amostra.status_code == 422 and "outra amostra" in outra_amostra.json()["detail"]
    invalido = novo_cassete(client, numero, numero, rotulo="1A")
    assert invalido.status_code == 422
    # A próxima sugestão continua depois da maior letra usada no caso.
    assert novo_cassete(client, numero, f"{numero}-F2").json()["cassetes"][-1]["rotulo"] == "C"


def test_fragmentos_de_1_a_10_ou_varios(client):
    numero = assumido(client)
    ambos = novo_cassete(client, numero, numero, quantidadeFragmentos=3, fragmentosVarios=True)
    assert ambos.status_code == 422
    assert novo_cassete(client, numero, numero, quantidadeFragmentos=11).status_code == 400
    assert novo_cassete(client, numero, numero, quantidadeFragmentos=0).status_code == 400
    varios = novo_cassete(client, numero, numero, fragmentosVarios=True).json()["cassetes"][0]
    assert varios["fragmentosVarios"] is True and varios["quantidadeFragmentos"] is None


def test_coloracoes_do_catalogo_com_he_implicita(client):
    numero = assumido(client)
    bancada = client.get(REGISTRO, headers=token(client, "macroscopia"), params={"numero": numero}).json()
    codigos = {item["codigo"] for item in bancada["catalogoColoracoes"]}
    assert "GIEMSA" in codigos and "HE" not in codigos
    he = novo_cassete(client, numero, numero, coloracoesEspeciais=["HE"])
    assert he.status_code == 422 and "H&E" in he.json()["detail"]
    assert novo_cassete(client, numero, numero, coloracoesEspeciais=["INVENTADA"]).status_code == 422
    cassete = novo_cassete(client, numero, numero, coloracoesEspeciais=["giemsa", "PAS", "GIEMSA"]).json()["cassetes"][0]
    # Mesmo código que o Processamento grava em `coloracao` da lâmina (M10).
    assert cassete["coloracoesEspeciais"] == ["GIEMSA", "PAS"]


def test_atalho_um_cassete_por_amostra_e_idempotente(client):
    numero = assumido(client)
    cabecalho = token(client, "macroscopia")
    novo_cassete(client, numero, numero)  # a amostra 1 já tem o A
    resposta = client.post(f"{CASSETES}/por-amostra", headers=cabecalho, json={"numeroInterno": numero}).json()
    assert resposta["criados"] == 1
    assert rotulos_por_amostra(resposta["cassetes"]) == {numero: ["A"], f"{numero}-F2": ["B"]}
    de_novo = client.post(f"{CASSETES}/por-amostra", headers=cabecalho, json={"numeroInterno": numero}).json()
    assert de_novo["criados"] == 0 and len(de_novo["cassetes"]) == 2


def test_remocao_logica_some_da_arvore_e_nao_reaproveita_codigo(client):
    numero = assumido(client)
    cabecalho = token(client, "macroscopia")
    a = novo_cassete(client, numero, numero).json()["cassetes"][0]
    resposta = client.delete(CASSETES, headers=cabecalho, params={"numero": numero, "codigo": a["codigo"]})
    assert resposta.status_code == 200 and resposta.json()["cassetes"] == []
    caso = client.get(f"/api/ap/casos/{numero}", headers=cabecalho).json()
    assert all(raiz["filhos"] == [] for raiz in caso["materiais"])
    banco = client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        payload = conexao.execute("SELECT payload FROM ap_itens_material WHERE codigo = ?", (a["codigo"],)).fetchone()[0]
    assert '"removidoEm"' in payload  # sem DELETE físico
    novo = novo_cassete(client, numero, numero).json()["cassetes"][0]
    assert novo["rotulo"] == "A" and novo["codigo"] != a["codigo"]


def test_conclusao_exige_cassete_ou_justificativa_e_fragmentos(client):
    numero = assumido(client)
    cabecalho = token(client, "macroscopia")
    sem_clivagem = client.post(CONCLUSAO, headers=cabecalho, json=formulario(numero))
    assert sem_clivagem.status_code == 422
    assert "cassete da amostra 2" in sem_clivagem.json()["detail"] and "amostra 3" in sem_clivagem.json()["detail"]

    novo_cassete(client, numero, numero)  # A sem fragmentos
    descricoes = formulario(numero)["descricoesAmostras"]
    descricoes[1]["justificativaSemCassete"] = "MATERIAL_EM_FIXADOR"
    sem_fragmentos = client.post(CONCLUSAO, headers=cabecalho, json=formulario(numero, descricoesAmostras=descricoes))
    assert sem_fragmentos.status_code == 422 and "fragmentos do cassete A" in sem_fragmentos.json()["detail"]

    a = client.get(REGISTRO, headers=cabecalho, params={"numero": numero}).json()["cassetes"][0]
    alterar(client, numero, a, fragmentosVarios=True, coloracoesEspeciais=["GIEMSA"])
    concluido = client.post(CONCLUSAO, headers=cabecalho, json=formulario(numero, descricoesAmostras=descricoes))
    assert concluido.status_code == 200, concluido.text
    laudo = concluido.json()["registro"]["descricaoMacroscopica"]
    assert "Cassetes: A (Vários; Giemsa)." in laudo
    assert "Sem cassete: material todo em fixador." in laudo
    caso = client.get(f"/api/ap/casos/{numero}", headers=cabecalho).json()
    campos = {campo["rotulo"]: campo["valor"] for campo in caso["registros"][-1]["campos"]}
    assert campos["Clivagem"] == "1 cassete · vários"


def test_cassetes_ficam_imutaveis_apos_a_conclusao(client):
    numero = clivado(client)
    cabecalho = token(client, "macroscopia")
    assert client.post(CONCLUSAO, headers=cabecalho, json=formulario(numero)).status_code == 200
    a = client.get(REGISTRO, headers=cabecalho, params={"numero": numero}).json()["cassetes"][0]
    assert alterar(client, numero, a, quantidadeFragmentos=5).status_code == 409
    assert client.delete(CASSETES, headers=cabecalho, params={"numero": numero, "codigo": a["codigo"]}).status_code == 409
    assert novo_cassete(client, numero, numero).status_code == 409
    assert client.post(f"{CASSETES}/por-amostra", headers=cabecalho, json={"numeroInterno": numero}).status_code == 409
    caso = client.get(f"/api/ap/casos/{numero}", headers=cabecalho).json()
    assert [filho["rotulo"] for filho in caso["materiais"][0]["filhos"]] == ["A"]


def test_clivagem_exige_permissao_e_caso_assumido(client):
    numero = receber_hp(client, "7712340:HP")
    pendente = novo_cassete(client, numero, numero)
    assert pendente.status_code == 409 and "Assuma o caso" in pendente.json()["detail"]
    sem_permissao = client.post(CASSETES, headers=token(client, "recepcionista"),
                                json={"numeroInterno": numero, "codigoAmostra": numero})
    assert sem_permissao.status_code == 403


def test_falha_na_auditoria_do_cassete_nao_grava_o_item(client, monkeypatch):
    numero = assumido(client)

    async def falhar(*args, **kwargs):
        raise RuntimeError("auditoria indisponível")

    with monkeypatch.context() as patch, pytest.raises(RuntimeError):
        patch.setattr("src.controllers.reception_controller.registrar_auditoria", falhar)
        novo_cassete(client, numero, numero)
    assert client.get(REGISTRO, headers=token(client, "macroscopia"), params={"numero": numero}).json()["cassetes"] == []
