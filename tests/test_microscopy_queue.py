"""Testes da fila de trabalho da Microscopia: elegibilidade, ordem, projeção e RBAC."""

import json
import sqlite3

import pytest

from src.auth.authorization import Perfil, Permissao, resolver_permissoes

FILA = "/api/ap/microscopia/fila"
PERFIS_AUTORIZADOS = ["residente", "patologista", "admin", "recepcao-coordenacao"]
PERFIS_NEGADOS = [
    "recepcionista",
    "macroscopia",
    "processamento",
    "ihq",
    "citotecnico",
    "arquivo",
    "sem-perfil",
]


def token(client, username: str) -> dict[str, str]:
    """Faz login por uma identidade mock e retorna o cabeçalho bearer."""
    resposta = client.post("/api/login", data={"username": username, "password": "demo"})
    assert resposta.status_code == 200
    return {"Authorization": f"Bearer {resposta.json()['access_token']}"}


def criar_caso(
    client,
    numero: str,
    *,
    tipo: str = "HP",
    status: str = "EM_MICROSCOPIA",
    etapa: str = "MICROSCOPIA",
    urgente: bool = False,
    desde: str = "2026-11-10T10:00:00.000Z",
    materiais: tuple[str, ...] = ("BIÓPSIA GÁSTRICA",),
) -> None:
    """Insere um caso fictício diretamente no banco de teste, com a solicitação associada."""
    codigo = numero.replace("/", "").replace("-", "")
    grupo_id = f"{codigo}:{tipo}"
    solicitacao = {
        "id": grupo_id,
        "codigoSolicitacao": codigo,
        "tipoExameSugerido": tipo,
        "situacaoRecepcao": "RECEBIDA",
        "dataSolicitacao": "2026-11-01",
        "prontuario": f"PRON-{codigo}",
        "nomePaciente": f"PACIENTE FICTICIO {numero}",
        "amostras": [
            {"numeroAmostra": str(i + 1), "descricaoMaterial": descricao}
            for i, descricao in enumerate(materiais)
        ],
        "casoNumero": numero,
    }
    caso = {
        "etapaAtual": etapa,
        "etapaAtualDesde": desde,
        "dataEntradaSap": desde,
        "urgente": urgente,
        "procedimento": "Biópsia fictícia",
        "etapas": [],
        "registros": [],
    }
    database = client.app.state.app_db.engine.url.database
    with sqlite3.connect(database) as connection:
        connection.execute(
            "INSERT INTO ap_solicitacoes "
            "(id, codigo_solicitacao, tipo_exame, situacao_recepcao, data_solicitacao, caso_numero, payload) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (grupo_id, codigo, tipo, "RECEBIDA", solicitacao["dataSolicitacao"], numero, json.dumps(solicitacao)),
        )
        connection.execute(
            "INSERT INTO ap_casos (numero_interno, solicitacao_id, tipo_exame, status, data_entrada, payload) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (numero, grupo_id, tipo, status, desde, json.dumps(caso)),
        )


def contar_auditoria(client) -> int:
    """Conta registros da trilha de auditoria no banco de teste."""
    database = client.app.state.app_db.engine.url.database
    with sqlite3.connect(database) as connection:
        return connection.execute("SELECT COUNT(*) FROM audit_logs").fetchone()[0]


def numeros(resposta) -> list[str]:
    """Extrai a ordem dos números internos da resposta da fila."""
    return [item["numeroInterno"] for item in resposta.json()]


@pytest.mark.parametrize("username", PERFIS_AUTORIZADOS)
def test_residente_e_patologista_consultam_a_fila(client, username):
    criar_caso(client, "HP-9001/26")
    resposta = client.get(FILA, headers=token(client, username))
    assert resposta.status_code == 200
    assert numeros(resposta) == ["HP-9001/26"]


@pytest.mark.parametrize("username", PERFIS_NEGADOS)
def test_demais_perfis_nao_consultam_a_fila(client, username):
    criar_caso(client, "HP-9001/26")
    resposta = client.get(FILA, headers=token(client, username))
    assert resposta.status_code == 403
    assert "HP-9001/26" not in resposta.text


def test_fila_exige_autenticacao(client):
    assert client.get(FILA).status_code == 401
    assert client.get(FILA, headers={"Authorization": "Bearer invalido"}).status_code == 401


def test_permissao_da_fila_vai_para_residente_patologista_e_administrador():
    com_acesso = {Perfil.MEDICO_RESIDENTE, Perfil.PATOLOGISTA_PRECEPTOR, Perfil.COORDENACAO_ADMINISTRADOR}
    for perfil in Perfil:
        tem = Permissao.MICROSCOPIA_CONSULTAR.value in resolver_permissoes([perfil.value])
        assert tem == (perfil in com_acesso), perfil
    # Perfil combinado soma permissões; sem perfil com acesso, nada é concedido.
    assert Permissao.MICROSCOPIA_CONSULTAR.value in resolver_permissoes(
        [Perfil.RECEPCIONISTA.value, Perfil.COORDENACAO_ADMINISTRADOR.value]
    )
    assert Permissao.MICROSCOPIA_CONSULTAR.value not in resolver_permissoes(
        [Perfil.RECEPCIONISTA.value, Perfil.CITOTECNICO.value]
    )

def test_somente_casos_hp_em_microscopia_entram_na_fila(client):
    criar_caso(client, "HP-9001/26")
    criar_caso(client, "HP-9002/26", status="EM_PROCESSAMENTO", etapa="PROCESSAMENTO")
    criar_caso(client, "HP-9003/26", status="AGUARDANDO_APROVACAO", etapa="APROVACAO")
    criar_caso(client, "HP-9004/26", status="CANCELADO")
    criar_caso(client, "HP-9005/26", status="DEVOLVIDO")
    criar_caso(client, "HP-9006/26", status="ARQUIVADO", etapa="ARQUIVO")
    criar_caso(client, "HP-9007/26", status="EM_MICROSCOPIA", etapa="MACROSCOPIA")
    criar_caso(client, "CG-9001/26", tipo="CG")
    criar_caso(client, "CCV-9001/26", tipo="CCV")
    criar_caso(client, "CO-9001/26", tipo="CO")
    criar_caso(client, "REV-9001/26", tipo="REVISAO", status="RECEBIDO")
    resposta = client.get(FILA, headers=token(client, "residente"))
    assert resposta.status_code == 200
    assert numeros(resposta) == ["HP-9001/26"]


def test_fila_vazia_responde_sucesso_com_lista_vazia(client):
    resposta = client.get(FILA, headers=token(client, "patologista"))
    assert resposta.status_code == 200
    assert resposta.json() == []


def test_urgentes_primeiro_e_mais_antigos_na_etapa_antes(client):
    criar_caso(client, "HP-9001/26", desde="2026-11-12T10:00:00.000Z")
    criar_caso(client, "HP-9002/26", desde="2026-11-10T10:00:00.000Z")
    criar_caso(client, "HP-9003/26", desde="2026-11-11T10:00:00.000Z", urgente=True)
    criar_caso(client, "HP-9004/26", desde="2026-11-13T10:00:00.000Z", urgente=True)
    resposta = client.get(FILA, headers=token(client, "residente"))
    assert numeros(resposta) == ["HP-9003/26", "HP-9004/26", "HP-9002/26", "HP-9001/26"]


def test_item_da_fila_tem_apenas_a_projecao_definida(client):
    criar_caso(client, "HP-9001/26", urgente=True, materiais=("BIÓPSIA GÁSTRICA", "BIÓPSIA GÁSTRICA", "ÚTERO"))
    (item,) = client.get(FILA, headers=token(client, "residente")).json()
    assert set(item) == {
        "numeroInterno", "tipoExame", "codigoSolicitacao", "nomePaciente",
        "prontuario", "material", "urgente", "etapaAtualDesde",
    }
    assert item["numeroInterno"] == "HP-9001/26"
    assert item["tipoExame"] == "HP"
    assert item["codigoSolicitacao"] == "HP900126"
    assert item["nomePaciente"] == "PACIENTE FICTICIO HP-9001/26"
    assert item["prontuario"] == "PRON-HP900126"
    assert item["material"] == "BIÓPSIA GÁSTRICA · ÚTERO"
    assert item["urgente"] is True
    assert item["etapaAtualDesde"] == "2026-11-10T10:00:00.000Z"


def test_material_ausente_e_informado_como_ausencia(client):
    criar_caso(client, "HP-9001/26", materiais=())
    (item,) = client.get(FILA, headers=token(client, "residente")).json()
    assert item["material"] == "Material não informado"


def test_consulta_da_fila_nao_altera_dados_nem_audita(client):
    criar_caso(client, "HP-9001/26")
    antes = contar_auditoria(client)
    headers = token(client, "residente")
    primeira = client.get(FILA, headers=headers).json()
    segunda = client.get(FILA, headers=headers).json()
    assert primeira == segunda
    assert contar_auditoria(client) == antes
    caso = client.get("/api/ap/casos/HP-9001/26", headers=headers).json()
    assert caso["status"] == "EM_MICROSCOPIA"
    assert caso["etapaAtual"] == "MICROSCOPIA"


def test_fixture_de_demonstracao_exibe_o_caso_hp_em_microscopia(demo_client):
    resposta = demo_client.get(FILA, headers=token(demo_client, "residente"))
    assert resposta.status_code == 200
    # CG-0001/26 e CO-0002/26 também estão em EM_MICROSCOPIA, mas não são HP.
    # HP-0006/26 e HP-0007/26 seguem para a Microscopia em paralelo à IHQ (IHQ-D01, IHQ-0013).
    assert sorted(numeros(resposta)) == ["HP-0005/26", "HP-0006/26", "HP-0007/26"]
