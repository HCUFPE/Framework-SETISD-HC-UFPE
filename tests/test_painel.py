"""Testes do Painel da Coordenação: contagens por etapa, totais, ausência de dados do paciente e RBAC."""

import asyncio
import json
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from src.auth.authorization import Perfil, Permissao, resolver_permissoes
from src.controllers.painel_controller import PainelController

RESUMO = "/api/ap/painel/resumo"
PERFIS_NEGADOS = [
    "recepcionista", "macroscopia", "processamento", "ihq",
    "residente", "patologista", "citotecnico", "arquivo", "sem-perfil",
]
AGORA = datetime.now(timezone.utc)


def token(client, username: str) -> dict[str, str]:
    """Faz login por uma identidade mock e retorna o cabeçalho bearer."""
    resposta = client.post("/api/login", data={"username": username, "password": "demo"})
    assert resposta.status_code == 200
    return {"Authorization": f"Bearer {resposta.json()['access_token']}"}


def iso(horas_atras: float) -> str:
    """Instante ISO (UTC, com `Z`) `horas_atras` antes do relógio dos testes."""
    return (AGORA - timedelta(hours=horas_atras)).isoformat().replace("+00:00", "Z")


def criar_caso(
    client,
    numero: str,
    ocorrencias: list[tuple[str, str, str | None, str | None]],
    *,
    status: str = "EM_PROCESSAMENTO",
    urgente: bool = False,
    tipo: str = "HP",
) -> None:
    """Insere caso, solicitação (com dados fictícios do paciente) e ocorrências `(etapa, status, iniciada, concluida)`."""
    codigo = numero.replace("/", "").replace("-", "")
    grupo_id = f"{codigo}:{tipo}"
    solicitacao = {
        "id": grupo_id, "codigoSolicitacao": codigo, "prontuario": f"PRON-{codigo}",
        "nomePaciente": f"PACIENTE FICTICIO {numero}", "dataNascimento": "1970-01-01",
    }
    caso = {"urgente": urgente, "etapas": []}
    database = client.app.state.app_db.engine.url.database
    with sqlite3.connect(database) as connection:
        connection.execute(
            "INSERT INTO ap_solicitacoes (id, codigo_solicitacao, tipo_exame, situacao_recepcao, "
            "data_solicitacao, caso_numero, payload) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (grupo_id, codigo, tipo, "RECEBIDA", "2026-11-01", numero, json.dumps(solicitacao)),
        )
        connection.execute(
            "INSERT INTO ap_casos (numero_interno, solicitacao_id, tipo_exame, status, data_entrada, payload) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (numero, grupo_id, tipo, status, iso(500), json.dumps(caso)),
        )
        for sequencia, (etapa, status_etapa, iniciada, concluida) in enumerate(ocorrencias, start=1):
            connection.execute(
                "INSERT INTO ap_casos_etapa (caso_numero, etapa, sequencia, status, origem_execucao, "
                "iniciada_em, concluida_em, criado_em) VALUES (?, ?, ?, ?, 'INTERNA', ?, ?, ?)",
                (numero, etapa, sequencia, status_etapa, iniciada, concluida, iso(0)),
            )


def por_etapa(resposta) -> dict[str, dict]:
    """Indexa as linhas do painel pelo código da etapa."""
    return {linha["etapa"]: linha for linha in resposta.json()["etapas"]}


def massa_conhecida(client) -> None:
    """Massa de teste com contagem manual conhecida (ver asserts)."""
    recebido = ("RECEPCAO", "CONCLUIDA", iso(100), iso(100))
    # Processamento: 2 casos (1 urgente), entraram há 10h e há 60h (acima do prazo de 48h).
    criar_caso(client, "HP-0001/26", [recebido, ("MACROSCOPIA", "CONCLUIDA", iso(20), iso(10)),
                                      ("PROCESSAMENTO", "PENDENTE", None, None)], urgente=True)
    criar_caso(client, "HP-0002/26", [recebido, ("MACROSCOPIA", "CONCLUIDA", iso(90), iso(60)),
                                      ("PROCESSAMENTO", "EM_ANDAMENTO", iso(30), None)])
    # Microscopia: 1 caso urgente, entrou há 5h.
    criar_caso(client, "HP-0003/26", [recebido, ("PROCESSAMENTO", "CONCLUIDA", iso(8), iso(5)),
                                      ("MICROSCOPIA", "EM_ANDAMENTO", iso(4), None)],
               status="EM_MICROSCOPIA", urgente=True)
    # Laudos concluídos: hoje (Aprovação concluída há 1 min) e há 3 dias; o primeiro aguarda o Arquivo.
    criar_caso(client, "HP-0004/26", [recebido, ("APROVACAO", "CONCLUIDA", iso(2), iso(1 / 60)),
                                      ("ARQUIVO", "PENDENTE", None, None)], status="LAUDO_CONCLUIDO")
    criar_caso(client, "HP-0005/26", [recebido, ("APROVACAO", "CONCLUIDA", iso(80), iso(72))],
               status="LAUDO_CONCLUIDO")
    # Fora do andamento, mesmo com ocorrência ativa: cancelado, devolvido e arquivado.
    criar_caso(client, "HP-0006/26", [recebido, ("MACROSCOPIA", "PENDENTE", None, None)], status="CANCELADO")
    criar_caso(client, "HP-0007/26", [recebido, ("MACROSCOPIA", "PENDENTE", None, None)],
               status="DEVOLVIDO", urgente=True)
    criar_caso(client, "HP-0008/26", [recebido, ("ARQUIVO", "PENDENTE", None, None)], status="ARQUIVADO")
    # Retorno: a ocorrência dispensada não conta; vale a nova ocorrência ativa da Macroscopia.
    criar_caso(client, "HP-0009/26", [recebido, ("MACROSCOPIA", "CONCLUIDA", iso(50), iso(40)),
                                      ("PROCESSAMENTO", "DISPENSADA", None, iso(3)),
                                      ("MACROSCOPIA", "PENDENTE", None, None)], status="EM_MACROSCOPIA")


def test_contagens_por_etapa_e_totais(client):
    massa_conhecida(client)
    resposta = client.get(RESUMO, headers=token(client, "admin"))
    assert resposta.status_code == 200
    etapas = por_etapa(resposta)
    assert [linha["etapa"] for linha in resposta.json()["etapas"]] == [
        "RECEPCAO", "MACROSCOPIA", "PROCESSAMENTO", "MICROSCOPIA", "APROVACAO", "ARQUIVO",
    ]
    contagens = {etapa: (linha["ativos"], linha["urgentes"]) for etapa, linha in etapas.items()}
    assert contagens == {
        "RECEPCAO": (0, 0), "MACROSCOPIA": (1, 0), "PROCESSAMENTO": (2, 1),
        "MICROSCOPIA": (1, 1), "APROVACAO": (0, 0), "ARQUIVO": (1, 0),
    }

    processamento = etapas["PROCESSAMENTO"]
    # Entradas há 10h e 60h: média 35h, máximo 60h; só o de 60h passa do prazo de 48h.
    assert processamento["tempoMedioMinutos"] == pytest.approx(35 * 60, abs=2)
    assert processamento["tempoMaximoMinutos"] == pytest.approx(60 * 60, abs=2)
    assert processamento["acimaDoPrazo"] == 1
    assert processamento["prazoHoras"] == 48
    assert etapas["MICROSCOPIA"]["tempoMaximoMinutos"] == pytest.approx(5 * 60, abs=2)
    assert etapas["RECEPCAO"]["tempoMedioMinutos"] is None

    totais = resposta.json()["totais"]
    assert totais["ativos"] == 5
    assert totais["urgentes"] == 2
    assert totais["cancelados"] == 1
    assert totais["devolvidos"] == 1
    assert totais["concluidos7Dias"] == 2
    assert totais["acimaDoPrazo"] == 1


def test_concluidos_hoje_usa_o_dia_civil_do_hospital():
    agora = datetime(2026, 12, 10, 15, 0, tzinfo=timezone.utc)  # 12h em Recife
    casos = [{"numeroInterno": n, "tipoExame": "HP", "status": "LAUDO_CONCLUIDO", "urgente": False}
             for n in ("A", "B", "C", "D")]
    conclusoes = {
        "A": "2026-12-10T03:30:00Z",  # 00h30 de 10/12 em Recife: hoje
        "B": "2026-12-10T02:30:00Z",  # 23h30 de 09/12 em Recife: ontem
        "C": "2026-12-04T03:00:00Z",  # 00h de 04/12: dentro dos 7 dias (04 a 10/12)
        "D": "2026-12-04T02:59:00Z",  # 23h59 de 03/12: fora
    }
    ocorrencias = [
        {"casoNumero": n, "etapa": "APROVACAO", "sequencia": 1, "status": "CONCLUIDA",
         "iniciadaEm": None, "concluidaEm": data, "criadoEm": data}
        for n, data in conclusoes.items()
    ]

    class Fake:
        async def listar_casos(self):
            return casos

        async def listar_ocorrencias(self):
            return ocorrencias

    totais = asyncio.run(PainelController(Fake()).resumo(agora))["totais"]
    assert totais["concluidosHoje"] == 1
    assert totais["concluidos7Dias"] == 3


def test_resposta_nao_contem_dados_identificaveis_do_paciente(client):
    massa_conhecida(client)
    resposta = client.get(RESUMO, headers=token(client, "admin"))
    assert resposta.status_code == 200
    texto = resposta.text
    for proibido in ("PACIENTE FICTICIO", "PRON-", "1970-01-01", "nomePaciente", "prontuario",
                     "dataNascimento", "codigoSolicitacao", "HP-000"):
        assert proibido not in texto
    assert set(resposta.json()) == {"geradoEm", "totais", "etapas"}


def test_painel_vazio_responde_sucesso_com_zeros(client):
    resposta = client.get(RESUMO, headers=token(client, "admin"))
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["totais"]["ativos"] == 0
    assert all(linha["ativos"] == 0 and linha["tempoMedioMinutos"] is None for linha in corpo["etapas"])


def test_consulta_nao_grava_auditoria(client):
    massa_conhecida(client)
    database = client.app.state.app_db.engine.url.database
    with sqlite3.connect(database) as connection:
        antes = connection.execute("SELECT COUNT(*) FROM audit_logs").fetchone()[0]
    assert client.get(RESUMO, headers=token(client, "admin")).status_code == 200
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM audit_logs").fetchone()[0] == antes


@pytest.mark.parametrize("username", PERFIS_NEGADOS)
def test_perfis_sem_permissao_recebem_403(client, username):
    massa_conhecida(client)
    resposta = client.get(RESUMO, headers=token(client, username))
    assert resposta.status_code == 403
    assert "totais" not in resposta.text


def test_perfil_combinado_com_coordenacao_acessa(client):
    assert client.get(RESUMO, headers=token(client, "recepcao-coordenacao")).status_code == 200


def test_painel_exige_autenticacao(client):
    assert client.get(RESUMO).status_code == 401
    assert client.get(RESUMO, headers={"Authorization": "Bearer invalido"}).status_code == 401


def test_permissao_do_painel_so_para_coordenacao():
    for perfil in Perfil:
        tem = Permissao.PAINEL_CONSULTAR.value in resolver_permissoes([perfil.value])
        assert tem == (perfil is Perfil.COORDENACAO_ADMINISTRADOR), perfil
