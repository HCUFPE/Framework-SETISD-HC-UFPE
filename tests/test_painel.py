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
RECIFE = timezone(timedelta(hours=-3))


def token(client, username: str) -> dict[str, str]:
    """Faz login por uma identidade mock e retorna o cabeçalho bearer."""
    resposta = client.post("/api/login", data={"username": username, "password": "demo"})
    assert resposta.status_code == 200
    return {"Authorization": f"Bearer {resposta.json()['access_token']}"}


def iso(horas_atras: float) -> str:
    """Instante ISO (UTC, com `Z`) `horas_atras` antes do relógio dos testes."""
    # Relógio lido na hora do uso: um valor fixo na importação atrasa conforme a suíte demora.
    return (datetime.now(timezone.utc) - timedelta(hours=horas_atras)).isoformat().replace("+00:00", "Z")


def ontem_em_recife(hora: int) -> str:
    """Instante ISO (UTC) de ontem, na hora cheia informada do horário de Recife."""
    ontem = (datetime.now(RECIFE) - timedelta(days=1)).replace(hour=hora, minute=0, second=0, microsecond=0)
    return ontem.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def criar_solicitacao_aguardando(client, grupo_id: str, codigo: str) -> None:
    """Insere solicitação aguardando recebimento, com dados fictícios do paciente no payload."""
    payload = {
        "id": grupo_id, "codigoSolicitacao": codigo, "prontuario": f"PRON-{codigo}",
        "nomePaciente": f"PACIENTE AGUARDANDO {codigo}", "dataNascimento": "1980-02-02", "urgente": True,
    }
    database = client.app.state.app_db.engine.url.database
    with sqlite3.connect(database) as connection:
        connection.execute(
            "INSERT INTO ap_solicitacoes (id, codigo_solicitacao, tipo_exame, situacao_recepcao, "
            "data_solicitacao, payload) VALUES (?, ?, ?, 'AGUARDANDO_RECEBIMENTO', '2026-12-01', ?)",
            (grupo_id, codigo, grupo_id.split(":")[1], json.dumps(payload)),
        )


def contar_aguardando(client) -> int:
    """Códigos de solicitação distintos aguardando recebimento (inclui a carga mínima dos testes)."""
    database = client.app.state.app_db.engine.url.database
    with sqlite3.connect(database) as connection:
        return connection.execute(
            "SELECT COUNT(DISTINCT codigo_solicitacao) FROM ap_solicitacoes "
            "WHERE situacao_recepcao = 'AGUARDANDO_RECEBIMENTO'"
        ).fetchone()[0]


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
    # Arquivado ontem: Aprovação às 09h e Arquivo às 11h (Recife). Conta como concluído, não como ativo.
    criar_caso(client, "HP-0010/26", [recebido,
                                      ("APROVACAO", "CONCLUIDA", ontem_em_recife(8), ontem_em_recife(9)),
                                      ("ARQUIVO", "CONCLUIDA", ontem_em_recife(10), ontem_em_recife(11))],
               status="ARQUIVADO")
    # Recepção: 2 códigos aguardando (um deles com dois grupos de exame).
    criar_solicitacao_aguardando(client, "PAINEL0001:HP", "PAINEL0001")
    criar_solicitacao_aguardando(client, "PAINEL0001:CG", "PAINEL0001")
    criar_solicitacao_aguardando(client, "PAINEL0002:HP", "PAINEL0002")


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
        "RECEPCAO": (contar_aguardando(client), None), "MACROSCOPIA": (1, 0), "PROCESSAMENTO": (2, 1),
        "MICROSCOPIA": (1, 1), "APROVACAO": (0, 0), "ARQUIVO": (1, 0),
    }

    processamento = etapas["PROCESSAMENTO"]
    # Entradas há 10h e 60h: média 35h, máximo 60h; só o de 60h passa do prazo de 48h.
    assert processamento["tempoMedioMinutos"] == pytest.approx(35 * 60, abs=2)
    assert processamento["tempoMaximoMinutos"] == pytest.approx(60 * 60, abs=2)
    assert processamento["acimaDoPrazo"] == 1
    assert processamento["prazoHoras"] == 48
    assert etapas["MICROSCOPIA"]["tempoMaximoMinutos"] == pytest.approx(5 * 60, abs=2)
    recepcao = etapas["RECEPCAO"]
    assert recepcao["contagem"] == "solicitacoes"
    assert (recepcao["tempoMedioMinutos"], recepcao["tempoMaximoMinutos"], recepcao["prazoHoras"]) == (None, None, None)

    totais = resposta.json()["totais"]
    assert totais["ativos"] == 5
    assert totais["urgentes"] == 2
    assert totais["cancelados"] == 1
    assert totais["devolvidos"] == 1
    # HP-0004 (há 1 min), HP-0005 (há 3 dias) e HP-0010 (arquivado, aprovado ontem às 09h).
    assert totais["concluidos7Dias"] == 3
    assert totais["acimaDoPrazo"] == 1


class ProviderFalso:
    """Provider em memória para testar as regras do controller com relógio fixo."""

    def __init__(self, casos, ocorrencias, aguardando: int = 0):
        self.casos, self.ocorrencias, self.aguardando = casos, ocorrencias, aguardando

    async def listar_casos(self):
        return self.casos

    async def listar_ocorrencias(self):
        return self.ocorrencias

    async def contar_solicitacoes_aguardando(self):
        return self.aguardando


def ocorrencia(caso: str, etapa: str, sequencia: int, status: str, concluida: str | None = None) -> dict:
    """Ocorrência no formato do provider."""
    return {"casoNumero": caso, "etapa": etapa, "sequencia": sequencia, "status": status,
            "iniciadaEm": None, "concluidaEm": concluida, "criadoEm": concluida or "2026-12-01T00:00:00Z"}


def test_concluidos_hoje_usa_o_dia_civil_do_hospital():
    agora = datetime(2026, 12, 10, 15, 0, tzinfo=timezone.utc)  # 12h em Recife
    status = {"A": "LAUDO_CONCLUIDO", "B": "LAUDO_CONCLUIDO", "C": "LAUDO_CONCLUIDO",
              "D": "LAUDO_CONCLUIDO", "E": "ARQUIVADO", "F": "EM_ARQUIVAMENTO"}
    casos = [{"numeroInterno": n, "tipoExame": "HP", "status": s, "urgente": False} for n, s in status.items()]
    conclusoes = {
        "A": "2026-12-10T03:30:00Z",  # 00h30 de 10/12 em Recife: hoje
        "B": "2026-12-10T02:30:00Z",  # 23h30 de 09/12 em Recife: ontem
        "C": "2026-12-04T03:00:00Z",  # 00h de 04/12: dentro dos 7 dias (04 a 10/12)
        "D": "2026-12-04T02:59:00Z",  # 23h59 de 03/12: fora
        "E": "2026-12-10T12:00:00Z",  # 09h de hoje; arquivado às 11h do mesmo dia
        "F": "2026-12-08T15:00:00Z",  # 12h de 08/12; em arquivamento
    }
    ocorrencias = [ocorrencia(n, "APROVACAO", 1, "CONCLUIDA", data) for n, data in conclusoes.items()]
    ocorrencias.append(ocorrencia("E", "ARQUIVO", 2, "CONCLUIDA", "2026-12-10T14:00:00Z"))
    ocorrencias.append(ocorrencia("F", "ARQUIVO", 2, "PENDENTE"))

    resumo = asyncio.run(PainelController(ProviderFalso(casos, ocorrencias)).resumo(agora))
    assert resumo["totais"]["concluidosHoje"] == 2  # A e E
    assert resumo["totais"]["concluidos7Dias"] == 5  # A, B, C, E e F
    # O arquivado não volta ao andamento; o caso em arquivamento segue ativo no Arquivo.
    assert resumo["totais"]["ativos"] == 1


def test_etapas_seguem_a_ordem_de_exibicao():
    agora = datetime(2026, 12, 10, 15, 0, tzinfo=timezone.utc)
    casos = [{"numeroInterno": n, "tipoExame": t, "status": "EM_ANDAMENTO", "urgente": False}
             for n, t in (("IHQ-1", "HP"), ("CO-1", "CO"))]
    ocorrencias = [ocorrencia("IHQ-1", "IHQ", 1, "PENDENTE"), ocorrencia("CO-1", "CONGELACAO", 1, "PENDENTE")]
    resumo = asyncio.run(PainelController(ProviderFalso(casos, ocorrencias, aguardando=3)).resumo(agora))
    assert [linha["etapa"] for linha in resumo["etapas"]] == [
        "RECEPCAO", "MACROSCOPIA", "CONGELACAO", "PROCESSAMENTO", "IHQ", "MICROSCOPIA", "APROVACAO", "ARQUIVO",
    ]
    assert resumo["etapas"][0]["ativos"] == 3


def test_recepcao_conta_solicitacoes_aguardando_sem_dados_do_paciente(client):
    antes = por_etapa(client.get(RESUMO, headers=token(client, "admin")))["RECEPCAO"]["ativos"]
    criar_solicitacao_aguardando(client, "PAINEL0001:HP", "PAINEL0001")
    criar_solicitacao_aguardando(client, "PAINEL0001:CG", "PAINEL0001")
    criar_solicitacao_aguardando(client, "PAINEL0002:HP", "PAINEL0002")
    resposta = client.get(RESUMO, headers=token(client, "admin"))
    recepcao = por_etapa(resposta)["RECEPCAO"]
    assert recepcao["ativos"] == antes + 2  # códigos distintos, como o contador do menu
    assert recepcao["urgentes"] is None and recepcao["prazoHoras"] is None
    for proibido in ("PACIENTE AGUARDANDO", "PRON-", "1980-02-02", "PAINEL000"):
        assert proibido not in resposta.text


def test_resposta_nao_contem_dados_identificaveis_do_paciente(client):
    massa_conhecida(client)
    resposta = client.get(RESUMO, headers=token(client, "admin"))
    assert resposta.status_code == 200
    texto = resposta.text
    for proibido in ("PACIENTE FICTICIO", "PACIENTE AGUARDANDO", "PRON-", "1970-01-01", "1980-02-02",
                     "nomePaciente", "prontuario", "dataNascimento", "codigoSolicitacao", "HP-00", "PAINEL000"):
        assert proibido not in texto
    assert set(resposta.json()) == {"geradoEm", "totais", "etapas"}


def test_painel_vazio_responde_sucesso_com_zeros(client):
    resposta = client.get(RESUMO, headers=token(client, "admin"))
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["totais"]["ativos"] == 0
    casos = [linha for linha in corpo["etapas"] if linha["contagem"] == "casos"]
    assert all(linha["ativos"] == 0 and linha["tempoMedioMinutos"] is None for linha in casos)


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


def test_ihq_paralela_conta_na_microscopia_e_na_ihq_com_entrada_propria():
    """PAI-0002: o caso ativo em Microscopia e em IHQ (IHQ-D01) aparece nas duas linhas e uma vez nos totais."""
    agora = datetime(2026, 12, 10, 15, 0, tzinfo=timezone.utc)
    casos = [{"numeroInterno": "HP-1", "tipoExame": "HP", "status": "EM_MICROSCOPIA", "urgente": True}]
    ocorrencias = [
        ocorrencia("HP-1", "PROCESSAMENTO", 1, "CONCLUIDA", "2026-12-01T15:00:00Z"),  # 9 dias atrás
        ocorrencia("HP-1", "MICROSCOPIA", 2, "PENDENTE"),
        {
            "casoNumero": "HP-1", "etapa": "IHQ", "sequencia": 3, "status": "EM_ANDAMENTO",
            "iniciadaEm": "2026-12-09T15:00:00Z", "concluidaEm": None,  # há 24 h
            "criadoEm": "2026-12-09T14:00:00Z", "codigoInternoIhq": "IH-0001/26",
        },
    ]
    resumo = asyncio.run(PainelController(ProviderFalso(casos, ocorrencias)).resumo(agora))
    linhas = {linha["etapa"]: linha for linha in resumo["etapas"]}
    assert linhas["MICROSCOPIA"]["ativos"] == 1 and linhas["IHQ"]["ativos"] == 1
    assert linhas["MICROSCOPIA"]["urgentes"] == 1 and linhas["IHQ"]["urgentes"] == 1
    # Microscopia entra pelo fim do Processamento; a IHQ, pelo próprio início.
    assert linhas["MICROSCOPIA"]["tempoMaximoMinutos"] == 9 * 24 * 60
    assert linhas["IHQ"]["tempoMaximoMinutos"] == 24 * 60
    assert linhas["MICROSCOPIA"]["acimaDoPrazo"] == 1 and linhas["IHQ"]["acimaDoPrazo"] == 0
    assert resumo["totais"]["ativos"] == 1
    assert resumo["totais"]["urgentes"] == 1
    assert resumo["totais"]["acimaDoPrazo"] == 1


def test_ihq_concluida_nao_serve_de_entrada_para_etapa_linear():
    """A Aprovação entra pela conclusão da Microscopia, mesmo que a IHQ paralela tenha terminado depois."""
    agora = datetime(2026, 12, 10, 15, 0, tzinfo=timezone.utc)
    casos = [{"numeroInterno": "HP-2", "tipoExame": "HP", "status": "AGUARDANDO_APROVACAO", "urgente": False}]
    ocorrencias = [
        ocorrencia("HP-2", "MICROSCOPIA", 1, "CONCLUIDA", "2026-12-10T05:00:00Z"),  # há 10 h
        {
            "casoNumero": "HP-2", "etapa": "IHQ", "sequencia": 2, "status": "CONCLUIDA",
            "iniciadaEm": "2026-12-08T15:00:00Z", "concluidaEm": "2026-12-10T13:00:00Z",
            "criadoEm": "2026-12-08T15:00:00Z", "codigoInternoIhq": "IH-0002/26",
        },
        ocorrencia("HP-2", "APROVACAO", 3, "PENDENTE"),
    ]
    resumo = asyncio.run(PainelController(ProviderFalso(casos, ocorrencias)).resumo(agora))
    linhas = {linha["etapa"]: linha for linha in resumo["etapas"]}
    assert linhas["APROVACAO"]["tempoMaximoMinutos"] == 10 * 60
    assert "IHQ" not in linhas
