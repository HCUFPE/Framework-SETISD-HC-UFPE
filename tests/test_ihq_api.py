"""Testes da fundação de IHQ, módulo de documentos, RBAC e normalização de legados (IHQ-0001/0011)."""

import asyncio
import hashlib
import json
from pathlib import Path
import sqlite3

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import event

from src.auth.authorization import Perfil, Permissao, resolver_permissoes
from src.helpers.ihq_helper import (
    derivar_status_exame,
    exame_imutavel,
    resumo_anticorpos_rodadas,
)
from src.providers.implementations.caso_etapa_sqlite_provider import CasoEtapaSqliteProvider
from src.providers.implementations.documento_sqlite_provider import DocumentoSqliteProvider
from src.providers.implementations.ihq_sqlite_provider import (
    ANTICORPOS_PROVISORIOS,
    LAB_AC_CAMARGO,
    LAB_DEMO_FICTICIO,
    IhqSqliteProvider,
)
from tests.test_reception_api import receber, token


DOCUMENTOS = "/api/ap/documentos"
FILA_IHQ = "/api/ap/ihq/fila"
CHEGADAS_IHQ = "/api/ap/ihq/chegadas"
BANCADA_IHQ = "/api/ap/ihq/bancada"
RODADAS_IHQ = "/api/ap/ihq/rodadas"
CONCLUSAO_RODADA_IHQ = "/api/ap/ihq/rodadas/conclusao"
CONCLUSAO_IHQ = "/api/ap/ihq/conclusao"


# --- 1. Máquina de estados e helper de IHQ -----------------------------------------


def test_derivar_status_exame_respeita_precedencia_e_imutabilidade():
    for encerrado in ("CANCELADA", "RETORNADA_MICROSCOPIA", "RESULTADO_REGISTRADO"):
        assert exame_imutavel(encerrado) is True
        assert (
            derivar_status_exame(
                encerrado,
                [{"viaExecucao": "INTERNA", "status": "EM_EXECUCAO"}],
                chegada_registrada=True,
            )
            == encerrado
        )

    assert exame_imutavel("SOLICITADA") is False
    assert derivar_status_exame("SOLICITADA", [], chegada_registrada=False) == "SOLICITADA"
    assert (
        derivar_status_exame(
            "SOLICITADA",
            [{"viaExecucao": "INTERNA", "status": "PLANEJADA"}],
            chegada_registrada=False,
        )
        == "SOLICITADA"
    )
    assert (
        derivar_status_exame(
            "SOLICITADA",
            [{"viaExecucao": "INTERNA", "status": "PLANEJADA"}],
            chegada_registrada=True,
        )
        == "EM_EXECUCAO_INTERNA"
    )
    assert (
        derivar_status_exame(
            "EM_EXECUCAO_INTERNA",
            [
                {"viaExecucao": "INTERNA", "status": "EM_EXECUCAO"},
                {"viaExecucao": "EXTERNA", "status": "AGUARDANDO_RESULTADO"},
            ],
            chegada_registrada=True,
        )
        == "AGUARDANDO_EXTERNO"
    )
    assert (
        derivar_status_exame(
            "AGUARDANDO_EXTERNO",
            [{"id": 10, "viaExecucao": "EXTERNA", "status": "CONCLUIDA"}],
            chegada_registrada=True,
            rodadas_com_documento_ids={10},
        )
        == "RESULTADO_RECEBIDO"
    )
    assert (
        derivar_status_exame(
            "EM_EXECUCAO_INTERNA",
            [{"viaExecucao": "INTERNA", "status": "CONCLUIDA"}],
            chegada_registrada=True,
        )
        == "EM_EXECUCAO_INTERNA"
    )


def test_resumo_anticorpos_rodadas_ignora_canceladas_e_removidos():
    rodadas = [
        {
            "status": "CONCLUIDA",
            "anticorpos": [
                {"nome": "CK7", "status": "EXECUTADO"},
                {"nome": "CK20", "status": "EXECUTADO", "removidoEm": "2026-12-10T10:00:00Z"},
            ],
        },
        {
            "status": "CANCELADA",
            "anticorpos": [{"nome": "S100", "status": "EXECUTADO"}],
        },
        {
            "status": "EM_EXECUCAO",
            "anticorpos": [
                {"nome": "CK7", "status": "EXECUTADO"},
                {"nome": "CDX2", "status": "SOLICITADO"},
                {"nome": "TTF-1", "status": "CANCELADO"},
            ],
        },
    ]
    assert resumo_anticorpos_rodadas(rodadas) == ["CK7", "CDX2"]


# --- 2. Migração Alembic (upgrade / backfill / sem fictícios / downgrade) ----------


def test_migracao_alembic_promove_colunas_faz_backfill_sem_ficticios_e_faz_downgrade(
    tmp_path, monkeypatch
):
    caminho_db = tmp_path / "migracao_ihq.db"
    dsn = f"sqlite+aiosqlite:///{caminho_db.as_posix()}"
    monkeypatch.setenv("SQLITE_DSN", dsn)
    monkeypatch.setenv("APP_DB_URL", dsn)

    alembic_ini = Path(__file__).resolve().parents[1] / "alembic.ini"
    cfg = Config(str(alembic_ini))

    command.upgrade(cfg, "b3f1d7e9a240")

    with sqlite3.connect(caminho_db) as conexao:
        conexao.execute(
            "INSERT INTO ap_solicitacoes "
            "(id, codigo_solicitacao, tipo_exame, situacao_recepcao, data_solicitacao, payload) "
            "VALUES "
            "('7710642:HP', '7710642', 'HP', 'RECEBIDA', '2026-10-23', '{}'), "
            "('7710980:IHQ', '7710980', 'IHQ', 'RECEBIDA', '2026-10-29', '{}'), "
            "('7711236:IHQ', '7711236', 'IHQ', 'RECEBIDA', '2026-11-08', '{}')"
        )
        conexao.execute(
            "INSERT INTO ap_casos "
            "(numero_interno, solicitacao_id, tipo_exame, status, data_entrada, payload) "
            "VALUES ('HP-0005/26', '7710642:HP', 'HP', 'EM_MICROSCOPIA', '2026-10-24T12:00:00Z', '{}')"
        )
        payload_legado_1 = json.dumps(
            {
                "codigoInternoIhq": "IH-0001/26",
                "status": "RESULTADO_REGISTRADO",
                "resultadoTecnico": "Reações realizadas internamente; controles adequados.",
                "concluidaTecnicamenteEm": "2026-11-06T20:00:00.000Z",
            },
            ensure_ascii=False,
        )
        payload_legado_2 = json.dumps({"codigoInternoIhq": "IH-0003/26"}, ensure_ascii=False)
        conexao.execute(
            "INSERT INTO ap_exames_ihq (codigo_interno, caso_numero, solicitacao_id, payload) "
            "VALUES (?, 'HP-0005/26', '7710980:IHQ', ?), (?, 'HP-0005/26', '7711236:IHQ', ?)",
            ("IH-0001/26", payload_legado_1, "IH-0003/26", payload_legado_2),
        )
        conexao.commit()

    command.upgrade(cfg, "head")

    with sqlite3.connect(caminho_db) as conexao:
        tabelas = {
            linha[0]
            for linha in conexao.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        assert {
            "ap_anticorpos",
            "ap_laboratorios_externos",
            "ap_rodadas_ihq",
            "ap_rodadas_ihq_anticorpos",
            "ap_documentos",
        } <= tabelas

        colunas_etapa = {
            linha[1] for linha in conexao.execute("PRAGMA table_info(ap_casos_etapa)").fetchall()
        }
        assert "codigo_interno_ihq" in colunas_etapa

        exames = conexao.execute(
            "SELECT codigo_interno, status, concluida_tecnicamente_em, observacao_tecnica "
            "FROM ap_exames_ihq ORDER BY codigo_interno"
        ).fetchall()
        assert exames == [
            (
                "IH-0001/26",
                "RESULTADO_REGISTRADO",
                "2026-11-06T20:00:00.000Z",
                "Reações realizadas internamente; controles adequados.",
            ),
            ("IH-0003/26", "SOLICITADA", None, None),
        ]

        # A migração nunca insere catálogos nem rodadas fictícias em produção.
        assert conexao.execute("SELECT COUNT(*) FROM ap_anticorpos").fetchone() == (0,)
        assert conexao.execute("SELECT COUNT(*) FROM ap_laboratorios_externos").fetchone() == (0,)
        assert conexao.execute("SELECT COUNT(*) FROM ap_rodadas_ihq").fetchone() == (0,)

    command.downgrade(cfg, "b3f1d7e9a240")

    with sqlite3.connect(caminho_db) as conexao:
        tabelas_pos_downgrade = {
            linha[0]
            for linha in conexao.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        assert not (
            {
                "ap_anticorpos",
                "ap_laboratorios_externos",
                "ap_rodadas_ihq",
                "ap_rodadas_ihq_anticorpos",
                "ap_documentos",
            }
            & tabelas_pos_downgrade
        )
        colunas_ihq = {
            linha[1] for linha in conexao.execute("PRAGMA table_info(ap_exames_ihq)").fetchall()
        }
        assert colunas_ihq == {"codigo_interno", "caso_numero", "solicitacao_id", "payload"}
        colunas_etapa = {
            linha[1] for linha in conexao.execute("PRAGMA table_info(ap_casos_etapa)").fetchall()
        }
        assert "codigo_interno_ihq" not in colunas_etapa
        assert conexao.execute("SELECT COUNT(*) FROM ap_exames_ihq").fetchone() == (2,)

    command.upgrade(cfg, "head")


# --- 3. RBAC de IHQ e Documentos ---------------------------------------------------


def test_rbac_concede_permissoes_ihq_e_documentos_apenas_aos_perfis_autorizados(client):
    permissoes_ihq = set(resolver_permissoes([Perfil.TECNICO_IHQ.value]))
    assert {
        Permissao.IHQ_REGISTRAR.value,
        Permissao.IHQ_CONCLUIR.value,
        Permissao.DOCUMENTOS_CONSULTAR.value,
    } <= permissoes_ihq
    # IHQ-0017: a gestão de catálogos (IHQ-0006) ainda não tem endpoint e não recebe permissão.
    assert "ihq:gerenciar_catalogos" not in {p.value for p in Permissao}

    permissoes_admin = set(resolver_permissoes([Perfil.COORDENACAO_ADMINISTRADOR.value]))
    assert Permissao.DOCUMENTOS_CONSULTAR.value in permissoes_admin
    assert Permissao.IHQ_REGISTRAR.value not in permissoes_admin
    assert Permissao.IHQ_CONCLUIR.value not in permissoes_admin

    for perfil_medico in (Perfil.MEDICO_RESIDENTE, Perfil.PATOLOGISTA_PRECEPTOR):
        permissoes_medico = set(resolver_permissoes([perfil_medico.value]))
        assert Permissao.DOCUMENTOS_CONSULTAR.value in permissoes_medico
        assert not (
            {
                Permissao.IHQ_REGISTRAR.value,
                Permissao.IHQ_CONCLUIR.value,
            }
            & permissoes_medico
        )

    for perfil_negado in (
        Perfil.RECEPCIONISTA,
        Perfil.PROFISSIONAL_MACROSCOPIA,
        Perfil.TECNICO_PROCESSAMENTO,
        Perfil.CITOTECNICO,
        Perfil.TECNICO_ARQUIVO,
    ):
        permissoes = set(resolver_permissoes([perfil_negado.value]))
        assert not (
            {
                Permissao.IHQ_REGISTRAR.value,
                Permissao.IHQ_CONCLUIR.value,
                Permissao.DOCUMENTOS_CONSULTAR.value,
            }
            & permissoes
        )

    me_ihq = client.get("/api/users/me", headers=token(client, "ihq")).json()
    assert Permissao.IHQ_REGISTRAR.value in me_ihq["permissions"]
    assert Permissao.IHQ_CONCLUIR.value in me_ihq["permissions"]
    assert Permissao.DOCUMENTOS_CONSULTAR.value in me_ihq["permissions"]


# --- 4. Vínculo individual de ocorrências IHQ em `ap_casos_etapa` ------------------


def test_duas_ocorrencias_ihq_simultaneas_no_mesmo_caso_sao_isoladas_por_codigo(client):
    caso = receber(client)
    numero = caso["numeroInterno"]
    cabecalho_rec = token(client, "recepcionista")

    ihq1 = client.post(
        "/api/ap/recebimentos/ihq",
        headers=cabecalho_rec,
        json={
            "solicitacaoId": "7712356:IHQ",
            "casoOrigemNumero": numero,
            "divergenciaConfirmada": True,
        },
    )
    assert ihq1.status_code == 201, ihq1.text
    codigo_1 = ihq1.json()["ihq"]["codigoInternoIhq"]

    hp_marlene = receber(client, "7712385:HP")
    assert hp_marlene["numeroInterno"] != numero

    async def exercitar_ocorrencias() -> None:
        async with client.app.state.app_db.async_session_maker() as session:
            # Cria segunda IHQ diretamente na sessão para simular 2 exames ativos no mesmo caso.
            from src.providers.implementations.reception_sqlite_provider import (
                ReceptionSqliteProvider,
            )

            rec = ReceptionSqliteProvider(session)
            await rec.adicionar_ihq(
                numero,
                "7712385:IHQ",
                {
                    "codigoInternoIhq": "IH-0099/26",
                    "status": "SOLICITADA",
                    "solicitacaoAghuCodigo": "7712385",
                    "recebidaEm": "2026-12-10T10:00:00Z",
                    "registradaPor": {"login": "recepcionista", "nome": "Recepcionista SAP"},
                    "anticorpos": [],
                },
            )
            etapas = CasoEtapaSqliteProvider(session)
            oc_1 = await etapas.abrir_ocorrencia(numero, "IHQ", codigo_interno_ihq=codigo_1)
            oc_2 = await etapas.abrir_ocorrencia(numero, "IHQ", codigo_interno_ihq="IH-0099/26")

            responsavel = {"login": "ihq", "nome": "Técnico de IHQ"}
            await etapas.iniciar_ocorrencia(oc_1["id"], responsavel, "2026-12-10T10:05:00Z")
            await etapas.iniciar_ocorrencia(oc_2["id"], responsavel, "2026-12-10T10:06:00Z")

            concluida_1 = await etapas.concluir_ocorrencia(
                oc_1["id"], responsavel, "2026-12-10T11:00:00Z"
            )
            assert concluida_1 is not None and concluida_1["status"] == "CONCLUIDA"
            assert (
                await etapas.buscar_ocorrencia_ativa(numero, "IHQ", codigo_interno_ihq=codigo_1)
                is None
            )
            ativa_2 = await etapas.buscar_ocorrencia_ativa(
                numero, "IHQ", codigo_interno_ihq="IH-0099/26"
            )
            assert ativa_2 is not None
            assert ativa_2["id"] == oc_2["id"]
            assert ativa_2["status"] == "EM_ANDAMENTO"
            assert ativa_2["codigoInternoIhq"] == "IH-0099/26"
            await session.commit()

    asyncio.run(exercitar_ocorrencias())


# --- 5. Módulo genérico de Documentos (`/api/ap/documentos`) -----------------------


def test_documentos_exige_autenticacao_e_permissao_documentos_consultar(client):
    assert client.get(DOCUMENTOS).status_code == 401
    assert client.get(f"{DOCUMENTOS}/1").status_code == 401
    assert client.get(f"{DOCUMENTOS}/1/download").status_code == 401

    for usuario_negado in (
        "recepcionista",
        "macroscopia",
        "processamento",
        "citotecnico",
        "arquivo",
        "sem-perfil",
    ):
        resposta = client.get(DOCUMENTOS, headers=token(client, usuario_negado))
        assert resposta.status_code == 403, usuario_negado

    for usuario_autorizado in ("ihq", "residente", "patologista", "admin"):
        resposta = client.get(DOCUMENTOS, headers=token(client, usuario_autorizado))
        assert resposta.status_code == 200, usuario_autorizado
        assert "no-store" in resposta.headers.get("cache-control", "")
        assert resposta.json() == []


def test_documentos_listagem_download_no_store_soft_delete_e_protecao_de_caminho(
    client, tmp_path, monkeypatch
):
    pasta_docs = tmp_path / "documentos"
    pasta_docs.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr("src.config.settings.AP_DOCUMENTS_DIR", str(pasta_docs))

    caso = receber(client)
    numero = caso["numeroInterno"]
    conteudo_pdf = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"
    subpasta = pasta_docs / "ihq"
    subpasta.mkdir(parents=True, exist_ok=True)
    (subpasta / "laudo-externo.pdf").write_bytes(conteudo_pdf)
    (tmp_path / "fora.pdf").write_bytes(conteudo_pdf)

    async def popular_documentos() -> tuple[int, int]:
        async with client.app.state.app_db.async_session_maker() as session:
            provider = DocumentoSqliteProvider(session)
            valido = await provider.criar(
                {
                    "casoNumero": numero,
                    "tipoDocumento": "RESULTADO_IHQ_EXTERNA",
                    "nomeArquivo": "resultado_her2.pdf",
                    "storageKey": "ihq/laudo-externo.pdf",
                    "mimeType": "application/pdf",
                    "tamanhoBytes": len(conteudo_pdf),
                    "hashSha256": hashlib.sha256(conteudo_pdf).hexdigest(),
                    "enviadoPor": {"login": "ihq", "nome": "Técnico de IHQ"},
                    "enviadoEm": "2026-12-10T11:30:00Z",
                }
            )
            invalido = await provider.criar(
                {
                    "casoNumero": numero,
                    "tipoDocumento": "OUTRO",
                    "nomeArquivo": "fora.pdf",
                    "storageKey": "../fora.pdf",
                    "mimeType": "application/pdf",
                    "tamanhoBytes": len(conteudo_pdf),
                    "enviadoPor": {"login": "ihq", "nome": "Técnico de IHQ"},
                    "enviadoEm": "2026-12-10T11:31:00Z",
                }
            )
            await session.commit()
            return valido["id"], invalido["id"]

    doc_id, traversal_id = asyncio.run(popular_documentos())

    cabecalho = token(client, "residente")
    lista = client.get(
        DOCUMENTOS,
        headers=cabecalho,
        params={"casoNumero": numero, "tipoDocumento": "RESULTADO_IHQ_EXTERNA"},
    )
    assert lista.status_code == 200
    assert [item["id"] for item in lista.json()] == [doc_id]
    assert "storageKey" not in lista.json()[0]

    detalhe = client.get(f"{DOCUMENTOS}/{doc_id}", headers=cabecalho)
    assert detalhe.status_code == 200
    assert detalhe.json()["nomeArquivo"] == "resultado_her2.pdf"

    download = client.get(f"{DOCUMENTOS}/{doc_id}/download", headers=cabecalho)
    assert download.status_code == 200
    assert download.content == conteudo_pdf
    assert download.headers["content-type"].startswith("application/pdf")
    assert download.headers.get("content-disposition", "").startswith("inline")
    assert "no-store" in download.headers.get("cache-control", "")
    assert client.get(f"{DOCUMENTOS}/{doc_id}/download", headers=token(client, "arquivo")).status_code == 403

    # Tentativa de escapar de AP_DOCUMENTS_DIR responde 404.
    assert client.get(f"{DOCUMENTOS}/{traversal_id}/download", headers=cabecalho).status_code == 404

    async def remover_documento() -> None:
        async with client.app.state.app_db.async_session_maker() as session:
            removido = await DocumentoSqliteProvider(session).remover_logicamente(
                doc_id, "2026-12-10T12:00:00Z"
            )
            assert removido is not None and removido["removidoEm"] == "2026-12-10T12:00:00Z"
            await session.commit()

    asyncio.run(remover_documento())

    assert client.get(f"{DOCUMENTOS}/{doc_id}", headers=cabecalho).status_code == 404
    assert client.get(f"{DOCUMENTOS}/{doc_id}/download", headers=cabecalho).status_code == 404
    banco = client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        removido_em = conexao.execute(
            "SELECT removido_em FROM ap_documentos WHERE id = ?", (doc_id,)
        ).fetchone()
        assert removido_em == ("2026-12-10T12:00:00Z",)


# --- 6. Normalização idempotente dos registros legados da demo (IHQ-0011) ----------


def test_sincronizar_ihqs_legadas_normaliza_demo_e_e_idempotente(demo_client):
    banco = demo_client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        anticorpos = {
            linha[0] for linha in conexao.execute("SELECT nome FROM ap_anticorpos").fetchall()
        }
        labs = {
            linha[0]
            for linha in conexao.execute("SELECT nome FROM ap_laboratorios_externos").fetchall()
        }
        contagens_antes = (
            conexao.execute("SELECT COUNT(*) FROM ap_anticorpos").fetchone()[0],
            conexao.execute("SELECT COUNT(*) FROM ap_laboratorios_externos").fetchone()[0],
            conexao.execute("SELECT COUNT(*) FROM ap_rodadas_ihq").fetchone()[0],
            conexao.execute("SELECT COUNT(*) FROM ap_rodadas_ihq_anticorpos").fetchone()[0],
        )
        vinculos_etapa = dict(
            conexao.execute(
                "SELECT caso_numero, codigo_interno_ihq FROM ap_casos_etapa WHERE etapa = 'IHQ'"
            ).fetchall()
        )

    assert anticorpos == set(ANTICORPOS_PROVISORIOS)
    assert "Ki-67" in anticorpos and "HER2" in anticorpos
    assert {LAB_AC_CAMARGO, LAB_DEMO_FICTICIO} <= labs
    assert vinculos_etapa == {
        "HP-0005/26": "IH-0001/26",
        "HP-0006/26": "IH-0002/26",
        "HP-0007/26": "IH-0003/26",
    }

    cabecalho = token(demo_client, "ihq")
    caso_5 = demo_client.get("/api/ap/casos/HP-0005/26", headers=cabecalho).json()
    [ihq_1] = caso_5["ihqs"]
    assert ihq_1["codigoInternoIhq"] == "IH-0001/26"
    assert ihq_1["status"] == "RESULTADO_REGISTRADO"
    assert ihq_1["observacaoTecnica"] == "Reações realizadas internamente; controles adequados."
    assert len(ihq_1["rodadas"]) == 1
    r1_ihq1 = ihq_1["rodadas"][0]
    assert r1_ihq1["numeroRodada"] == 1
    assert r1_ihq1["viaExecucao"] == "INTERNA"
    assert r1_ihq1["status"] == "CONCLUIDA"
    assert r1_ihq1["blocosSelecionados"] == ["HP-0005/26-A"]
    assert [a["nome"] for a in r1_ihq1["anticorpos"]] == ["CK7", "CK20", "CDX2"]
    assert all(
        a["disponibilidadeVerificada"] == "INTERNO" and a["status"] == "EXECUTADO"
        for a in r1_ihq1["anticorpos"]
    )

    caso_6 = demo_client.get("/api/ap/casos/HP-0006/26", headers=cabecalho).json()
    [ihq_2] = caso_6["ihqs"]
    assert ihq_2["codigoInternoIhq"] == "IH-0002/26"
    assert ihq_2["status"] == "AGUARDANDO_EXTERNO"
    assert len(ihq_2["rodadas"]) == 1
    r1_ihq2 = ihq_2["rodadas"][0]
    assert r1_ihq2["numeroRodada"] == 1
    assert r1_ihq2["viaExecucao"] == "EXTERNA"
    assert r1_ihq2["status"] == "AGUARDANDO_RESULTADO"
    assert r1_ihq2["laboratorioExternoNome"] == LAB_DEMO_FICTICIO
    assert r1_ihq2["blocosSelecionados"] == ["HP-0006/26-A"]
    assert [
        (a["nome"], a["disponibilidadeVerificada"], a["status"]) for a in r1_ihq2["anticorpos"]
    ] == [("HER2", "EXTERNO", "SOLICITADO")]

    caso_7 = demo_client.get("/api/ap/casos/HP-0007/26", headers=cabecalho).json()
    [ihq_3] = caso_7["ihqs"]
    assert ihq_3["codigoInternoIhq"] == "IH-0003/26"
    assert ihq_3["status"] == "EM_EXECUCAO_INTERNA"
    assert len(ihq_3["rodadas"]) == 1
    r1_ihq3 = ihq_3["rodadas"][0]
    assert r1_ihq3["numeroRodada"] == 1
    assert r1_ihq3["viaExecucao"] == "INTERNA"
    assert r1_ihq3["status"] == "EM_EXECUCAO"
    assert r1_ihq3["blocosSelecionados"] == ["HP-0007/26-B"]
    assert [a["nome"] for a in r1_ihq3["anticorpos"]] == ["CD20", "CD3", "Ki-67"]
    assert all(
        a["disponibilidadeVerificada"] == "INTERNO" and a["status"] == "SOLICITADO"
        for a in r1_ihq3["anticorpos"]
    )

    async def reexecutar_sincronizacao() -> int:
        async with demo_client.app.state.app_db.async_session_maker() as session:
            alteracoes = await IhqSqliteProvider(session).sincronizar_ihqs_legadas()
            await session.commit()
            return alteracoes

    assert asyncio.run(reexecutar_sincronizacao()) == 0

    with sqlite3.connect(banco) as conexao:
        contagens_depois = (
            conexao.execute("SELECT COUNT(*) FROM ap_anticorpos").fetchone()[0],
            conexao.execute("SELECT COUNT(*) FROM ap_laboratorios_externos").fetchone()[0],
            conexao.execute("SELECT COUNT(*) FROM ap_rodadas_ihq").fetchone()[0],
            conexao.execute("SELECT COUNT(*) FROM ap_rodadas_ihq_anticorpos").fetchone()[0],
        )
    assert contagens_depois == contagens_antes == (17, 2, 3, 7)


# --- 7. Fila da IHQ e registro de chegada (IHQ-0002) -------------------------------


def _criar_bloco_ativo(client, numero_caso: str, rotulo: str = "A") -> str:
    """Simula o bloco gerado na Macroscopia para permitir a chegada da IHQ (IHQ-0019)."""
    codigo = f"{numero_caso}-{rotulo}"
    banco = client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        conexao.execute(
            "INSERT INTO ap_itens_material (codigo, caso_numero, codigo_pai, payload) VALUES (?, ?, NULL, ?)",
            (codigo, numero_caso, json.dumps({"tipoItem": "BLOCO", "rotulo": rotulo, "origem": "ROTINA"})),
        )
        conexao.commit()
    return codigo


def _vincular_ihq(
    client,
    solicitacao_id: str,
    caso_origem: str,
    *,
    divergencia: bool = True,
) -> dict:
    resposta = client.post(
        "/api/ap/recebimentos/ihq",
        headers=token(client, "recepcionista"),
        json={
            "solicitacaoId": solicitacao_id,
            "casoOrigemNumero": caso_origem,
            "divergenciaConfirmada": divergencia,
        },
    )
    assert resposta.status_code == 201, resposta.text
    return resposta.json()["ihq"]


def test_fila_e_chegadas_ihq_exigem_autenticacao_e_permissao_ihq_registrar(client):
    assert client.get(FILA_IHQ).status_code == 401
    assert client.post(CHEGADAS_IHQ, json={"codigo": "IH-0001/26"}).status_code == 401

    for usuario_negado in (
        "recepcionista",
        "macroscopia",
        "processamento",
        "residente",
        "patologista",
        "citotecnico",
        "arquivo",
        "admin",
        "sem-perfil",
    ):
        cabecalho = token(client, usuario_negado)
        assert client.get(FILA_IHQ, headers=cabecalho).status_code == 403, usuario_negado
        assert (
            client.post(CHEGADAS_IHQ, headers=cabecalho, json={"codigo": "IH-0001/26"}).status_code
            == 403
        ), usuario_negado

    assert client.get(FILA_IHQ, headers=token(client, "ihq")).status_code == 200


def test_fila_ihq_filtra_excluidos_ordena_urgentes_e_recebida_em_e_sinaliza_blocos(demo_client):
    # Recebe HP urgente sem macroscopia (0 blocos) e vincula IHQ pendente 7712385:IHQ.
    hp_urgente = demo_client.post(
        "/api/ap/recebimentos",
        headers=token(demo_client, "recepcionista"),
        json={
            "solicitacaoId": "7712385:HP",
            "tipoExame": "HP",
            "urgente": True,
            "procedimento": "Biópsia por agulha grossa",
        },
    )
    assert hp_urgente.status_code == 201, hp_urgente.text
    numero_hp_urgente = hp_urgente.json()["numeroInterno"]
    ihq_urgente = _vincular_ihq(demo_client, "7712385:IHQ", numero_hp_urgente, divergencia=False)

    # Vincula outra IHQ não urgente ao HP-0005/26 (que já tem 2 blocos).
    ihq_normal_nova = _vincular_ihq(demo_client, "7712356:IHQ", "HP-0005/26", divergencia=False)

    cabecalho = token(demo_client, "ihq")
    fila = demo_client.get(FILA_IHQ, headers=cabecalho)
    assert fila.status_code == 200, fila.text
    itens = fila.json()

    codigos = [item["codigoInternoIhq"] for item in itens]
    # IH-0001/26 (RESULTADO_REGISTRADO) não entra na fila ativa.
    assert "IH-0001/26" not in codigos
    # Urgente primeiro; depois ordem crescente de recebidaEm (IH-0002 -> IH-0003 -> nova).
    assert codigos == [
        ihq_urgente["codigoInternoIhq"],
        "IH-0002/26",
        "IH-0003/26",
        ihq_normal_nova["codigoInternoIhq"],
    ]

    por_codigo = {item["codigoInternoIhq"]: item for item in itens}
    assert por_codigo[ihq_urgente["codigoInternoIhq"]]["possuiBlocos"] is False
    assert por_codigo[ihq_urgente["codigoInternoIhq"]]["quantidadeBlocos"] == 0
    assert por_codigo["IH-0002/26"]["possuiBlocos"] is True
    assert por_codigo["IH-0002/26"]["quantidadeBlocos"] == 2
    assert por_codigo["IH-0003/26"]["possuiBlocos"] is True
    assert por_codigo["IH-0003/26"]["quantidadeBlocos"] == 2

    # Filtros: situacao, somenteUrgentes e busca (por nome, código IH, anticorpo).
    so_externas = demo_client.get(
        FILA_IHQ, headers=cabecalho, params={"situacao": "AGUARDANDO_EXTERNO"}
    ).json()
    assert [item["codigoInternoIhq"] for item in so_externas] == ["IH-0002/26"]

    so_urgentes = demo_client.get(
        FILA_IHQ, headers=cabecalho, params={"somenteUrgentes": "true"}
    ).json()
    assert [item["codigoInternoIhq"] for item in so_urgentes] == [ihq_urgente["codigoInternoIhq"]]

    busca_anticorpo = demo_client.get(
        FILA_IHQ, headers=cabecalho, params={"busca": "Ki-67"}
    ).json()
    assert [item["codigoInternoIhq"] for item in busca_anticorpo] == ["IH-0003/26"]

    busca_paciente = demo_client.get(
        FILA_IHQ, headers=cabecalho, params={"busca": "telma figueira"}
    ).json()
    assert [item["codigoInternoIhq"] for item in busca_paciente] == ["IH-0002/26"]

    # Cancelar a IHQ remove-a imediatamente da fila SQL.
    cancelamento = demo_client.post(
        "/api/ap/ihqs/cancelamento",
        headers=token(demo_client, "admin"),
        json={
            "codigoInternoIhq": ihq_normal_nova["codigoInternoIhq"],
            "motivo": "Cancelada para teste de filtro SQL",
        },
    )
    assert cancelamento.status_code == 200
    codigos_apos_cancelar = [
        item["codigoInternoIhq"] for item in demo_client.get(FILA_IHQ, headers=cabecalho).json()
    ]
    assert ihq_normal_nova["codigoInternoIhq"] not in codigos_apos_cancelar


def test_fila_ihq_conta_blocos_em_consulta_unica_em_lote_sem_n_mais_1(demo_client):
    cabecalho = token(demo_client, "ihq")
    engine_sync = demo_client.app.state.app_db.engine.sync_engine
    sqls: list[str] = []

    def capturar_sql(conn, cursor, statement, parameters, context, executemany):
        sqls.append(statement)

    event.listen(engine_sync, "before_cursor_execute", capturar_sql)
    try:
        sqls.clear()
        resp_1 = demo_client.get(FILA_IHQ, headers=cabecalho)
        assert resp_1.status_code == 200 and len(resp_1.json()) == 2
        consultas_materiais_1 = [s for s in sqls if "ap_itens_material" in s]
        consultas_rodadas_1 = [s for s in sqls if "ap_rodadas_ihq" in s]
        assert len(consultas_materiais_1) == 1
        assert len(consultas_rodadas_1) == 2  # 1 em ap_rodadas_ihq + 1 em ap_rodadas_ihq_anticorpos

        # Acrescenta mais 2 IHQs ativas em casos distintos e verifica que o nº de queries permanece constante.
        hp_novo = receber(demo_client, "7712385:HP")
        _vincular_ihq(demo_client, "7712385:IHQ", hp_novo["numeroInterno"], divergencia=False)
        _vincular_ihq(demo_client, "7712356:IHQ", "HP-0005/26", divergencia=False)

        sqls.clear()
        resp_2 = demo_client.get(FILA_IHQ, headers=cabecalho)
        assert resp_2.status_code == 200 and len(resp_2.json()) == 4
        consultas_materiais_2 = [s for s in sqls if "ap_itens_material" in s]
        consultas_rodadas_2 = [s for s in sqls if "ap_rodadas_ihq" in s]
        assert len(consultas_materiais_2) == 1
        assert len(consultas_rodadas_2) == 2
    finally:
        event.remove(engine_sync, "before_cursor_execute", capturar_sql)


def test_chegada_ihq_por_codigo_ih_preserva_status_hp_e_e_idempotente(client):
    hp = receber(client, "7712385:HP")
    numero_hp = hp["numeroInterno"]
    status_hp_inicial = hp["status"]
    etapa_hp_inicial = hp["etapaAtual"]
    ihq = _vincular_ihq(client, "7712385:IHQ", numero_hp, divergencia=False)
    codigo_ihq = ihq["codigoInternoIhq"]

    cabecalho = token(client, "ihq")
    # IHQ-0019: sem bloco ativo do HP a chegada responde 409 "aguardando blocos do HP".
    sem_bloco = client.post(CHEGADAS_IHQ, headers=cabecalho, json={"codigo": codigo_ihq})
    assert sem_bloco.status_code == 409
    assert "aguardando blocos do HP" in sem_bloco.json()["detail"]
    _criar_bloco_ativo(client, numero_hp)

    primeira = client.post(CHEGADAS_IHQ, headers=cabecalho, json={"codigo": codigo_ihq})
    assert primeira.status_code == 200, primeira.text
    corpo = primeira.json()
    assert corpo["registrada"] is True
    assert corpo["exame"]["status"] == "EM_EXECUCAO_INTERNA"
    assert corpo["ocorrencia"]["etapa"] == "IHQ"
    assert corpo["ocorrencia"]["status"] == "EM_ANDAMENTO"
    assert corpo["ocorrencia"]["codigoInternoIhq"] == codigo_ihq
    assert corpo["ocorrencia"]["responsavelInicio"]["login"] == "ihq"

    # Independência do HP: status e etapaAtual do caso não mudam.
    caso_apos = client.get(f"/api/ap/casos/{numero_hp}", headers=cabecalho).json()
    assert caso_apos["status"] == status_hp_inicial
    assert caso_apos["etapaAtual"] == etapa_hp_inicial
    eventos_ihq = [
        ev
        for ev in caso_apos["historico"]
        if ev["evento"] == "ETAPA_RECEBIDA" and ev["setor"] == "IHQ"
    ]
    assert len(eventos_ihq) == 1

    banco = client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        logs = conexao.execute(
            "SELECT categoria, recurso, dados_anteriores, dados_novos "
            "FROM audit_logs WHERE acao = 'IHQ_CHEGADA_REGISTRADA'"
        ).fetchall()
    assert len(logs) == 1
    assert logs[0][0] == "NEGOCIO_CLINICO"
    assert logs[0][1] == f"exame_ihq:{codigo_ihq}"
    assert json.loads(logs[0][2])["status"] == "SOLICITADA"
    assert json.loads(logs[0][3])["status"] == "EM_EXECUCAO_INTERNA"

    # Segunda leitura é idempotente e não duplica ocorrência, histórico nem auditoria.
    segunda = client.post(CHEGADAS_IHQ, headers=cabecalho, json={"codigo": codigo_ihq})
    assert segunda.status_code == 200, segunda.text
    assert segunda.json()["registrada"] is False
    assert segunda.json()["exame"]["status"] == "EM_EXECUCAO_INTERNA"

    with sqlite3.connect(banco) as conexao:
        assert (
            conexao.execute(
                "SELECT COUNT(*) FROM ap_casos_etapa WHERE caso_numero = ? AND etapa = 'IHQ'",
                (numero_hp,),
            ).fetchone()
            == (1,)
        )
        assert (
            conexao.execute(
                "SELECT COUNT(*) FROM audit_logs WHERE acao = 'IHQ_CHEGADA_REGISTRADA'"
            ).fetchone()
            == (1,)
        )


def test_chegada_ihq_resolve_caso_item_etiqueta_aghu_e_desambigua_duas_ihqs_com_409(demo_client):
    cabecalho = token(demo_client, "ihq")

    # 1. Resolução por caso de origem com 1 IHQ ativa (HP-0007/26 -> IH-0003/26, já em andamento).
    por_caso = demo_client.post(CHEGADAS_IHQ, headers=cabecalho, json={"codigo": "HP-0007/26"})
    assert por_caso.status_code == 200, por_caso.text
    assert por_caso.json()["exame"]["codigoInternoIhq"] == "IH-0003/26"
    assert por_caso.json()["registrada"] is False

    # 2. Resolução por item em ap_itens_material (bloco HP-0007/26-B).
    por_item = demo_client.post(CHEGADAS_IHQ, headers=cabecalho, json={"codigo": "HP-0007/26-B"})
    assert por_item.status_code == 200, por_item.text
    assert por_item.json()["exame"]["codigoInternoIhq"] == "IH-0003/26"

    # 3. Resolução por etiqueta AGHU (formato contínuo de 10 dígitos: 7 dígitos solicitação + 3 amostra).
    por_aghu = demo_client.post(CHEGADAS_IHQ, headers=cabecalho, json={"codigo": "7711236001"})
    assert por_aghu.status_code == 200, por_aghu.text
    assert por_aghu.json()["exame"]["codigoInternoIhq"] == "IH-0003/26"

    # 4. Vincula segunda IHQ ativa ao mesmo HP-0007/26 -> leitura por HP-0007/26 deve responder 409 listando ambos os IH.
    segunda_ihq = _vincular_ihq(demo_client, "7712372:IHQ", "HP-0007/26", divergencia=True)
    codigo_segunda = segunda_ihq["codigoInternoIhq"]

    ambiguo = demo_client.post(CHEGADAS_IHQ, headers=cabecalho, json={"codigo": "HP-0007/26"})
    assert ambiguo.status_code == 409
    assert "IH-0003/26" in ambiguo.json()["detail"]
    assert codigo_segunda in ambiguo.json()["detail"]

    # Leitura direta pelo código IH da segunda IHQ resolve sem ambiguidade e assume.
    direto = demo_client.post(CHEGADAS_IHQ, headers=cabecalho, json={"codigo": codigo_segunda})
    assert direto.status_code == 200, direto.text
    assert direto.json()["registrada"] is True
    assert direto.json()["ocorrencia"]["codigoInternoIhq"] == codigo_segunda

    # 5. Código inexistente responde 404.
    inexistente = demo_client.post(CHEGADAS_IHQ, headers=cabecalho, json={"codigo": "IH-9999/26"})
    assert inexistente.status_code == 404


def test_chegada_ihq_recusa_exame_cancelado_ou_concluido_com_409(demo_client):
    cabecalho = token(demo_client, "ihq")

    # IH-0001/26 está em RESULTADO_REGISTRADO.
    assert (
        demo_client.post(CHEGADAS_IHQ, headers=cabecalho, json={"codigo": "IH-0001/26"}).status_code
        == 409
    )

    # Cria e cancela uma nova IHQ.
    nova = _vincular_ihq(demo_client, "7712356:IHQ", "HP-0005/26", divergencia=False)
    codigo_cancelada = nova["codigoInternoIhq"]
    assert (
        demo_client.post(
            "/api/ap/ihqs/cancelamento",
            headers=token(demo_client, "admin"),
            json={"codigoInternoIhq": codigo_cancelada, "motivo": "Teste de bloqueio de chegada"},
        ).status_code
        == 200
    )
    assert (
        demo_client.post(
            CHEGADAS_IHQ, headers=cabecalho, json={"codigo": codigo_cancelada}
        ).status_code
        == 409
    )

    # Exame em RETORNADA_MICROSCOPIA também responde 409.
    banco = demo_client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        conexao.execute(
            "UPDATE ap_exames_ihq SET status = 'RETORNADA_MICROSCOPIA' WHERE codigo_interno = 'IH-0003/26'"
        )
        conexao.commit()
    assert (
        demo_client.post(CHEGADAS_IHQ, headers=cabecalho, json={"codigo": "IH-0003/26"}).status_code
        == 409
    )


def test_chegada_ihq_reverte_transacao_quando_auditoria_falha(client, monkeypatch):
    hp = receber(client, "7712385:HP")
    numero_hp = hp["numeroInterno"]
    ihq = _vincular_ihq(client, "7712385:IHQ", numero_hp, divergencia=False)
    codigo_ihq = ihq["codigoInternoIhq"]
    _criar_bloco_ativo(client, numero_hp)

    async def falhar(*args, **kwargs):
        raise RuntimeError("Falha simulada na auditoria de chegada IHQ")

    monkeypatch.setattr("src.controllers.ihq_controller.registrar_auditoria", falhar)
    with pytest.raises(RuntimeError, match="Falha simulada na auditoria de chegada IHQ"):
        client.post(CHEGADAS_IHQ, headers=token(client, "ihq"), json={"codigo": codigo_ihq})

    banco = client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        assert (
            conexao.execute(
                "SELECT status FROM ap_exames_ihq WHERE codigo_interno = ?", (codigo_ihq,)
            ).fetchone()
            == ("SOLICITADA",)
        )
        assert (
            conexao.execute(
                "SELECT COUNT(*) FROM ap_casos_etapa WHERE caso_numero = ? AND etapa = 'IHQ'",
                (numero_hp,),
            ).fetchone()
            == (0,)
        )
        historico = conexao.execute(
            "SELECT payload FROM ap_historico_caso WHERE caso_numero = ?", (numero_hp,)
        ).fetchall()
    assert all(
        json.loads(linha[0]).get("evento") != "ETAPA_RECEBIDA" for linha in historico
    )


# --- 8. Bancada, rodadas internas, conclusão técnica e fluxo E2E HP + IHQ (IHQ-0003)


def test_bancada_rodadas_multiplas_remocao_logica_e_imutabilidade_rodada_concluida(demo_client):
    cabecalho = token(demo_client, "ihq")
    resp_bancada = demo_client.get(BANCADA_IHQ, headers=cabecalho, params={"codigo": "IH-0003/26"})
    assert resp_bancada.status_code == 200, resp_bancada.text
    bancada = resp_bancada.json()
    assert bancada["editavel"] is True
    assert bancada["caso"]["numeroInterno"] == "HP-0007/26"
    assert [b["codigo"] for b in bancada["blocosDisponiveis"]] == ["HP-0007/26-A", "HP-0007/26-B"]
    assert len(bancada["catalogoAnticorpos"]) == 17
    assert len(bancada["rodadas"]) == 1

    rodada_1 = bancada["rodadas"][0]
    rodada_1_id = rodada_1["id"]
    cat_por_nome = {a["nome"]: a["id"] for a in bancada["catalogoAnticorpos"]}

    # Tentar concluir rodada 1 com anticorpos ainda SOLICITADO responde 422.
    assert (
        demo_client.post(
            CONCLUSAO_RODADA_IHQ,
            headers=cabecalho,
            json={"codigoInternoIhq": "IH-0003/26", "rodadaId": rodada_1_id},
        ).status_code
        == 422
    )

    # Edita rodada 1: executa CD20 e CD3, acrescenta CD30 EXECUTADO com nota técnica e remove Ki-67 logicamente.
    edicao = demo_client.put(
        RODADAS_IHQ,
        headers=cabecalho,
        json={
            "codigoInternoIhq": "IH-0003/26",
            "rodadaId": rodada_1_id,
            "blocosSelecionados": ["HP-0007/26-B"],
            "observacao": "Bateria inicial concluída internamente",
            "anticorpos": [
                {
                    "anticorpoId": cat_por_nome["CD20"],
                    "status": "EXECUTADO",
                    "observacaoTecnica": "Controle adequado",
                },
                {
                    "anticorpoId": cat_por_nome["CD3"],
                    "status": "EXECUTADO",
                    "observacaoTecnica": "Controle adequado",
                },
                {
                    "anticorpoId": cat_por_nome["CD30"],
                    "status": "EXECUTADO",
                    "observacaoTecnica": "Lâmina sem artefatos",
                },
            ],
        },
    )
    assert edicao.status_code == 200, edicao.text
    rodada_editada = edicao.json()["rodada"]
    assert [a["nome"] for a in rodada_editada["anticorpos"]] == ["CD20", "CD3", "CD30"]
    assert rodada_editada["observacao"] == "Bateria inicial concluída internamente"

    # Enviar {"observacao": None} limpa explicitamente o campo na rodada.
    limpeza_obs = demo_client.put(
        RODADAS_IHQ,
        headers=cabecalho,
        json={
            "codigoInternoIhq": "IH-0003/26",
            "rodadaId": rodada_1_id,
            "observacao": None,
        },
    )
    assert limpeza_obs.status_code == 200, limpeza_obs.text
    assert limpeza_obs.json()["rodada"]["observacao"] is None

    # Remoção lógica: Ki-67 permanece na tabela com `removido_em` preenchido (sem DELETE físico).
    banco = demo_client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        removido = conexao.execute(
            "SELECT removido_em FROM ap_rodadas_ihq_anticorpos "
            "WHERE rodada_ihq_id = ? AND anticorpo_id = ?",
            (rodada_1_id, cat_por_nome["Ki-67"]),
        ).fetchone()
    assert removido is not None and removido[0] is not None

    # Conclui Rodada 1 -> CONCLUIDA, resumo sincronizado e somente leitura (409 se editada).
    fechamento_r1 = demo_client.post(
        CONCLUSAO_RODADA_IHQ,
        headers=cabecalho,
        json={"codigoInternoIhq": "IH-0003/26", "rodadaId": rodada_1_id},
    )
    assert fechamento_r1.status_code == 200, fechamento_r1.text
    assert fechamento_r1.json()["rodada"]["status"] == "CONCLUIDA"
    assert fechamento_r1.json()["bancada"]["exame"]["anticorpos"] == ["CD20", "CD3", "CD30"]

    assert (
        demo_client.put(
            RODADAS_IHQ,
            headers=cabecalho,
            json={
                "codigoInternoIhq": "IH-0003/26",
                "rodadaId": rodada_1_id,
                "observacao": "Tentativa após conclusão",
            },
        ).status_code
        == 409
    )

    # Cria Rodada 2 sob o mesmo código IH-0003/26.
    criacao_r2 = demo_client.post(
        RODADAS_IHQ,
        headers=cabecalho,
        json={
            "codigoInternoIhq": "IH-0003/26",
            "blocosSelecionados": ["HP-0007/26-A"],
            "anticorpoIds": [cat_por_nome["Ki-67"]],
            "observacao": "Segunda bateria em bloco A",
        },
    )
    assert criacao_r2.status_code == 201, criacao_r2.text
    r2 = criacao_r2.json()["rodada"]
    assert r2["codigoInternoIhq"] == "IH-0003/26"
    assert r2["numeroRodada"] == 2
    assert r2["viaExecucao"] == "INTERNA"
    assert r2["status"] == "EM_EXECUCAO"
    assert r2["anticorpos"][0]["disponibilidadeVerificada"] == "INTERNO"
    assert [r["numeroRodada"] for r in criacao_r2.json()["bancada"]["rodadas"]] == [1, 2]


def test_validacoes_422_409_e_permissoes_de_rodadas_e_conclusao_tecnica(demo_client):
    cabecalho = token(demo_client, "ihq")
    bancada = demo_client.get(BANCADA_IHQ, headers=cabecalho, params={"codigo": "IH-0003/26"}).json()
    cat_por_nome = {a["nome"]: a["id"] for a in bancada["catalogoAnticorpos"]}
    rodada_1_id = bancada["rodadas"][0]["id"]

    # Bloco inexistente no caso de origem -> 422.
    assert (
        demo_client.post(
            RODADAS_IHQ,
            headers=cabecalho,
            json={
                "codigoInternoIhq": "IH-0003/26",
                "blocosSelecionados": ["HP-0007/26-Z"],
                "anticorpoIds": [cat_por_nome["CD20"]],
            },
        ).status_code
        == 422
    )

    # Anticorpo inexistente -> 422.
    assert (
        demo_client.post(
            RODADAS_IHQ,
            headers=cabecalho,
            json={
                "codigoInternoIhq": "IH-0003/26",
                "blocosSelecionados": ["HP-0007/26-A"],
                "anticorpoIds": [99999],
            },
        ).status_code
        == 422
    )

    # Conclusão da IHQ com rodada ainda EM_EXECUCAO -> 422.
    assert (
        demo_client.post(
            CONCLUSAO_IHQ,
            headers=cabecalho,
            json={"codigoInternoIhq": "IH-0003/26"},
        ).status_code
        == 422
    )

    # Rodada sem nenhum anticorpo EXECUTADO (todos CANCELADO) -> 422.
    assert (
        demo_client.put(
            RODADAS_IHQ,
            headers=cabecalho,
            json={
                "codigoInternoIhq": "IH-0003/26",
                "rodadaId": rodada_1_id,
                "anticorpos": [
                    {"anticorpoId": cat_por_nome["CD20"], "status": "CANCELADO"},
                ],
            },
        ).status_code
        == 200
    )
    assert (
        demo_client.post(
            CONCLUSAO_RODADA_IHQ,
            headers=cabecalho,
            json={"codigoInternoIhq": "IH-0003/26", "rodadaId": rodada_1_id},
        ).status_code
        == 422
    )

    # Perfis sem `ihq:concluir` recebem 403; sem token recebe 401.
    assert demo_client.post(CONCLUSAO_IHQ, json={"codigoInternoIhq": "IH-0003/26"}).status_code == 401
    for negado in ("recepcionista", "macroscopia", "processamento", "residente", "patologista", "admin"):
        assert (
            demo_client.post(
                CONCLUSAO_IHQ,
                headers=token(demo_client, negado),
                json={"codigoInternoIhq": "IH-0003/26"},
            ).status_code
            == 403
        )

    # Executa CD20, conclui Rodada 1 e conclui tecnicamente IH-0003/26 -> imutável (409).
    demo_client.put(
        RODADAS_IHQ,
        headers=cabecalho,
        json={
            "codigoInternoIhq": "IH-0003/26",
            "rodadaId": rodada_1_id,
            "anticorpos": [{"anticorpoId": cat_por_nome["CD20"], "status": "EXECUTADO"}],
        },
    )
    assert (
        demo_client.post(
            CONCLUSAO_RODADA_IHQ,
            headers=cabecalho,
            json={"codigoInternoIhq": "IH-0003/26", "rodadaId": rodada_1_id},
        ).status_code
        == 200
    )
    conclusao = demo_client.post(
        CONCLUSAO_IHQ,
        headers=cabecalho,
        json={
            "codigoInternoIhq": "IH-0003/26",
            "observacaoTecnica": "Controles internos adequados.",
        },
    )
    assert conclusao.status_code == 200, conclusao.text
    assert conclusao.json()["exame"]["status"] == "RETORNADA_MICROSCOPIA"
    assert conclusao.json()["ocorrencia"]["status"] == "CONCLUIDA"

    # Após RETORNADA_MICROSCOPIA, qualquer mutação direta responde 409.
    assert (
        demo_client.post(
            RODADAS_IHQ,
            headers=cabecalho,
            json={
                "codigoInternoIhq": "IH-0003/26",
                "blocosSelecionados": ["HP-0007/26-A"],
                "anticorpoIds": [cat_por_nome["CD3"]],
            },
        ).status_code
        == 409
    )
    assert (
        demo_client.post(
            CONCLUSAO_IHQ,
            headers=cabecalho,
            json={"codigoInternoIhq": "IH-0003/26"},
        ).status_code
        == 409
    )
    assert (
        demo_client.post(
            CHEGADAS_IHQ,
            headers=cabecalho,
            json={"codigo": "IH-0003/26"},
        ).status_code
        == 409
    )


def test_conclusao_tecnica_ihq_reverte_atomicamente_quando_auditoria_falha(demo_client, monkeypatch):
    cabecalho = token(demo_client, "ihq")
    bancada = demo_client.get(BANCADA_IHQ, headers=cabecalho, params={"codigo": "IH-0003/26"}).json()
    cat_por_nome = {a["nome"]: a["id"] for a in bancada["catalogoAnticorpos"]}
    rodada_1_id = bancada["rodadas"][0]["id"]

    assert (
        demo_client.put(
            RODADAS_IHQ,
            headers=cabecalho,
            json={
                "codigoInternoIhq": "IH-0003/26",
                "rodadaId": rodada_1_id,
                "anticorpos": [{"anticorpoId": cat_por_nome["CD20"], "status": "EXECUTADO"}],
            },
        ).status_code
        == 200
    )
    assert (
        demo_client.post(
            CONCLUSAO_RODADA_IHQ,
            headers=cabecalho,
            json={"codigoInternoIhq": "IH-0003/26", "rodadaId": rodada_1_id},
        ).status_code
        == 200
    )

    async def falhar(*args, **kwargs):
        raise RuntimeError("Falha simulada na auditoria de conclusão IHQ")

    monkeypatch.setattr("src.controllers.ihq_controller.registrar_auditoria", falhar)
    with pytest.raises(RuntimeError, match="Falha simulada na auditoria de conclusão IHQ"):
        demo_client.post(
            CONCLUSAO_IHQ,
            headers=cabecalho,
            json={"codigoInternoIhq": "IH-0003/26", "observacaoTecnica": "Deve sofrer rollback"},
        )

    banco = demo_client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        exame_row = conexao.execute(
            "SELECT status, concluida_tecnicamente_em, observacao_tecnica "
            "FROM ap_exames_ihq WHERE codigo_interno = 'IH-0003/26'"
        ).fetchone()
        etapa_row = conexao.execute(
            "SELECT status FROM ap_casos_etapa "
            "WHERE caso_numero = 'HP-0007/26' AND codigo_interno_ihq = 'IH-0003/26'"
        ).fetchone()
        eventos_conclusao = [
            json.loads(linha[0])
            for linha in conexao.execute(
                "SELECT payload FROM ap_historico_caso WHERE caso_numero = 'HP-0007/26'"
            ).fetchall()
            if json.loads(linha[0]).get("evento") == "IHQ_CONCLUIDA"
        ]
    assert exame_row == ("EM_EXECUCAO_INTERNA", None, None)
    assert etapa_row == ("EM_ANDAMENTO",)
    assert eventos_conclusao == []


def test_fluxo_ponta_a_ponta_hp_e_ihq_na_mesma_solicitacao_em_paralelo(client):
    """Recepção -> Macroscopia -> Processamento -> Microscopia em paralelo com toda a bancada de IHQ."""
    # 1. Recepção: recebe 7712385:HP e vincula 7712385:IHQ da mesma solicitação AGHU.
    hp = receber(client, "7712385:HP")
    numero_hp = hp["numeroInterno"]
    ihq = _vincular_ihq(client, "7712385:IHQ", numero_hp, divergencia=False)
    codigo_ihq = ihq["codigoInternoIhq"]

    # 2. Macroscopia: assume HP, cria cassete e conclui.
    cab_macro = token(client, "macroscopia")
    assert (
        client.post("/api/ap/macroscopia/chegadas", headers=cab_macro, json={"codigo": numero_hp}).status_code
        == 200
    )
    cassete_resp = client.post(
        "/api/ap/macroscopia/cassetes",
        headers=cab_macro,
        json={"numeroInterno": numero_hp, "codigoAmostra": numero_hp},
    )
    assert cassete_resp.status_code == 200, cassete_resp.text
    cassete = cassete_resp.json()["cassetes"][0]
    codigo_bloco = cassete["codigo"]
    assert (
        client.put(
            "/api/ap/macroscopia/cassetes",
            headers=cab_macro,
            json={
                "numeroInterno": numero_hp,
                "codigo": codigo_bloco,
                "rotulo": cassete["rotulo"],
                "quantidadeFragmentos": 1,
            },
        ).status_code
        == 200
    )
    conclusao_macro = client.post(
        "/api/ap/macroscopia/conclusao",
        headers=cab_macro,
        json={
            "numeroInterno": numero_hp,
            "versao": 0,
            "tipoMaterial": "Mama esquerda",
            "sobraEmFixador": False,
            "rotaProcessamento": "HISTOTECNICO",
            "textoLaudo": f"{numero_hp} — Fragmento de core biopsy de mama esquerda incluído no cassete A.",
            "descricoesAmostras": [
                {"codigoAmostra": numero_hp, "texto": "Fragmento filiforme de mama esquerda."}
            ],
        },
    )
    assert conclusao_macro.status_code == 200, conclusao_macro.text

    # 3. Processamento: assume HP, gera lâminas sugeridas e conclui -> encaminha à Microscopia.
    cab_proc = token(client, "processamento")
    assert (
        client.post("/api/ap/processamento/chegadas", headers=cab_proc, json={"codigo": numero_hp}).status_code
        == 200
    )
    assert (
        client.post(
            "/api/ap/processamento/laminas/sugeridas",
            headers=cab_proc,
            json={"numeroInterno": numero_hp},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/ap/processamento/conclusao",
            headers=cab_proc,
            json={"numeroInterno": numero_hp},
        ).status_code
        == 200
    )

    # Confirma que o HP entrou na fila da Microscopia.
    cab_res = token(client, "residente")
    fila_micro_antes = client.get("/api/ap/microscopia/fila", headers=cab_res).json()
    assert numero_hp in [item["numeroInterno"] for item in fila_micro_antes]

    # 4. IHQ em paralelo: fila -> chegada -> rodada interna -> edição -> conclusão de rodada -> conclusão técnica.
    cab_ihq = token(client, "ihq")
    fila_ihq = client.get(FILA_IHQ, headers=cab_ihq).json()
    assert len(fila_ihq) == 1
    assert fila_ihq[0]["codigoInternoIhq"] == codigo_ihq
    assert fila_ihq[0]["possuiBlocos"] is True
    assert fila_ihq[0]["quantidadeBlocos"] == 1

    chegada_ihq = client.post(CHEGADAS_IHQ, headers=cab_ihq, json={"codigo": codigo_ihq})
    assert chegada_ihq.status_code == 200 and chegada_ihq.json()["registrada"] is True

    # Mesmo durante a IHQ, o HP permanece na fila da Microscopia sem alteração de status.
    fila_micro_durante = client.get("/api/ap/microscopia/fila", headers=cab_res).json()
    assert numero_hp in [item["numeroInterno"] for item in fila_micro_durante]

    bancada = client.get(BANCADA_IHQ, headers=cab_ihq, params={"codigo": codigo_ihq}).json()
    cat = {a["nome"]: a["id"] for a in bancada["catalogoAnticorpos"]}

    rodada = client.post(
        RODADAS_IHQ,
        headers=cab_ihq,
        json={
            "codigoInternoIhq": codigo_ihq,
            "blocosSelecionados": [codigo_bloco],
            "anticorpoIds": [cat["RE"], cat["RP"], cat["Ki-67"]],
            "observacao": "Painel prognóstico de mama",
        },
    )
    assert rodada.status_code == 201, rodada.text
    rodada_id = rodada.json()["rodada"]["id"]

    assert (
        client.put(
            RODADAS_IHQ,
            headers=cab_ihq,
            json={
                "codigoInternoIhq": codigo_ihq,
                "rodadaId": rodada_id,
                "anticorpos": [
                    {"anticorpoId": cat["RE"], "status": "EXECUTADO", "observacaoTecnica": "Controle adequado"},
                    {"anticorpoId": cat["RP"], "status": "EXECUTADO", "observacaoTecnica": "Controle adequado"},
                    {"anticorpoId": cat["Ki-67"], "status": "EXECUTADO", "observacaoTecnica": "Controle adequado"},
                ],
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            CONCLUSAO_RODADA_IHQ,
            headers=cab_ihq,
            json={"codigoInternoIhq": codigo_ihq, "rodadaId": rodada_id},
        ).status_code
        == 200
    )

    conclusao_ihq = client.post(
        CONCLUSAO_IHQ,
        headers=cab_ihq,
        json={
            "codigoInternoIhq": codigo_ihq,
            "observacaoTecnica": "Reações internas concluídas com controles positivos adequados.",
        },
    )
    assert conclusao_ihq.status_code == 200, conclusao_ihq.text
    assert conclusao_ihq.json()["exame"]["status"] == "RETORNADA_MICROSCOPIA"
    assert conclusao_ihq.json()["ocorrencia"]["status"] == "CONCLUIDA"

    # A IHQ sai da fila ativa do setor, mas o HP continua intacto na fila da Microscopia!
    assert client.get(FILA_IHQ, headers=cab_ihq).json() == []
    fila_micro_depois = client.get("/api/ap/microscopia/fila", headers=cab_res).json()
    assert numero_hp in [item["numeroInterno"] for item in fila_micro_depois]

    detalhe = client.get(f"/api/ap/casos/{numero_hp}", headers=cab_res).json()
    assert detalhe["status"] == "EM_MICROSCOPIA"
    assert detalhe["etapaAtual"] == "MICROSCOPIA"
    [ihq_detalhe] = detalhe["ihqs"]
    assert ihq_detalhe["status"] == "RETORNADA_MICROSCOPIA"
    assert ihq_detalhe["observacaoTecnica"] == "Reações internas concluídas com controles positivos adequados."
    assert ihq_detalhe["anticorpos"] == ["RE", "RP", "Ki-67"]
    assert len(ihq_detalhe["rodadas"]) == 1 and ihq_detalhe["rodadas"][0]["status"] == "CONCLUIDA"

    eventos_caso = {ev["evento"] for ev in detalhe["historico"]}
    assert {"ETAPA_RECEBIDA", "IHQ_RODADA_CRIADA", "IHQ_RODADA_CONCLUIDA", "IHQ_CONCLUIDA"} <= eventos_caso

    banco = client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        acoes_auditadas = {
            linha[0]
            for linha in conexao.execute(
                "SELECT acao FROM audit_logs WHERE categoria = 'NEGOCIO_CLINICO'"
            ).fetchall()
        }
    assert {
        "IHQ_CHEGADA_REGISTRADA",
        "IHQ_RODADA_CRIADA",
        "IHQ_RODADA_ATUALIZADA",
        "IHQ_RODADA_CONCLUIDA",
        "IHQ_CONCLUIDA",
    } <= acoes_auditadas




# --- 10. Dívida técnica IHQ-0013..IHQ-0021 --------------------------------------------


def test_sincronizacao_legada_libera_hp_em_ihq_para_microscopia_e_conclusao_preserva_fila(demo_client):
    """IHQ-0013: HP-0006/26 e HP-0007/26 seguem para a Microscopia em paralelo à IHQ (IHQ-D01)."""
    cab_res = token(demo_client, "residente")
    fila_micro = {item["numeroInterno"] for item in demo_client.get("/api/ap/microscopia/fila", headers=cab_res).json()}
    assert {"HP-0005/26", "HP-0006/26", "HP-0007/26"} <= fila_micro
    for numero in ("HP-0006/26", "HP-0007/26"):
        caso = demo_client.get(f"/api/ap/casos/{numero}", headers=cab_res).json()
        assert caso["status"] == "EM_MICROSCOPIA"
        assert caso["etapaAtual"] == "MICROSCOPIA"
        # A ocorrência IHQ continua aberta em paralelo, vinculada ao exame.
        ativas = {(e["etapa"], e["status"]) for e in caso["etapas"] if e["status"] in ("PENDENTE", "EM_ANDAMENTO")}
        assert ("IHQ", "EM_ANDAMENTO") in ativas and ("MICROSCOPIA", "PENDENTE") in ativas

    # Conclui IH-0003/26 na carga demo: o HP-0007/26 permanece na fila da Microscopia.
    cab_ihq = token(demo_client, "ihq")
    bancada = demo_client.get(BANCADA_IHQ, headers=cab_ihq, params={"codigo": "IH-0003/26"}).json()
    [rodada] = bancada["rodadas"]
    resp = demo_client.put(
        RODADAS_IHQ,
        headers=cab_ihq,
        json={
            "codigoInternoIhq": "IH-0003/26",
            "rodadaId": rodada["id"],
            "anticorpos": [{"anticorpoId": a["anticorpoId"], "status": "EXECUTADO"} for a in rodada["anticorpos"]],
        },
    )
    assert resp.status_code == 200, resp.text
    resp = demo_client.post(CONCLUSAO_RODADA_IHQ, headers=cab_ihq, json={"codigoInternoIhq": "IH-0003/26", "rodadaId": rodada["id"]})
    assert resp.status_code == 200, resp.text
    resp = demo_client.post(CONCLUSAO_IHQ, headers=cab_ihq, json={"codigoInternoIhq": "IH-0003/26"})
    assert resp.status_code == 200, resp.text

    caso_7 = demo_client.get("/api/ap/casos/HP-0007/26", headers=cab_res).json()
    assert caso_7["status"] == "EM_MICROSCOPIA"
    assert "HP-0007/26" in {item["numeroInterno"] for item in demo_client.get("/api/ap/microscopia/fila", headers=cab_res).json()}
    assert not any(e["etapa"] == "IHQ" and e["status"] in ("PENDENTE", "EM_ANDAMENTO") for e in caso_7["etapas"])

    # IH-0002/26 continua bloqueada para conclusão enquanto a rodada externa aguarda resultado (IHQ-0004).
    bloqueio = demo_client.post(CONCLUSAO_IHQ, headers=cab_ihq, json={"codigoInternoIhq": "IH-0002/26"})
    assert bloqueio.status_code == 422


def test_cancelamento_ihq_em_execucao_dispensa_ocorrencia_e_cancela_rodadas_abertas(demo_client):
    """IHQ-0014: cancelar IHQ em andamento encerra ocorrência e rodadas na mesma transação."""
    resp = demo_client.post(
        "/api/ap/ihqs/cancelamento",
        headers=token(demo_client, "admin"),
        json={"codigoInternoIhq": "IH-0003/26", "motivo": "Pedido suspenso pelo solicitante"},
    )
    assert resp.status_code == 200, resp.text
    caso = resp.json()
    assert caso["status"] == "EM_MICROSCOPIA"  # caso de origem preservado
    [ihq] = caso["ihqs"]
    assert ihq["status"] == "CANCELADA"
    assert [r["status"] for r in ihq["rodadas"]] == ["CANCELADA"]
    [ocorrencia_ihq] = [e for e in caso["etapas"] if e["etapa"] == "IHQ"]
    assert ocorrencia_ihq["status"] == "DISPENSADA"
    assert ocorrencia_ihq["observacao"].startswith("EXAME_CANCELADO: Pedido suspenso")

    cab_ihq = token(demo_client, "ihq")
    assert "IH-0003/26" not in {i["codigoInternoIhq"] for i in demo_client.get(FILA_IHQ, headers=cab_ihq).json()}
    bancada = demo_client.get(BANCADA_IHQ, headers=cab_ihq, params={"codigo": "IH-0003/26"}).json()
    assert bancada["editavel"] is False and bancada["ocorrencia"] is None

    banco = demo_client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        anterior, novo = conexao.execute(
            "SELECT dados_anteriores, dados_novos FROM audit_logs WHERE acao = 'EXAME_IHQ_CANCELADO' "
            "AND recurso = 'exame_ihq:IH-0003/26'"
        ).fetchone()
    anterior, novo = json.loads(anterior), json.loads(novo)
    assert [r["status"] for r in anterior["rodadasAbertas"]] == ["EM_EXECUCAO"]
    assert anterior["ocorrencia"]["status"] == "EM_ANDAMENTO"
    assert novo["ocorrencia"]["status"] == "DISPENSADA" and len(novo["rodadasCanceladas"]) == 1

    # Segundo cancelamento responde 409 (já cancelada).
    assert (
        demo_client.post(
            "/api/ap/ihqs/cancelamento",
            headers=token(demo_client, "admin"),
            json={"codigoInternoIhq": "IH-0003/26", "motivo": "Repetição"},
        ).status_code
        == 409
    )


def test_rodadas_sao_sequenciais_e_nova_rodada_exige_anterior_encerrada(demo_client):
    """IHQ-0018: com a Rodada 1 de IH-0003/26 em execução, criar outra responde 422."""
    cabecalho = token(demo_client, "ihq")
    bancada = demo_client.get(BANCADA_IHQ, headers=cabecalho, params={"codigo": "IH-0003/26"}).json()
    cat = {a["nome"]: a["id"] for a in bancada["catalogoAnticorpos"]}
    resp = demo_client.post(
        RODADAS_IHQ,
        headers=cabecalho,
        json={"codigoInternoIhq": "IH-0003/26", "blocosSelecionados": ["HP-0007/26-A"], "anticorpoIds": [cat["CD30"]]},
    )
    assert resp.status_code == 422
    assert "Conclua a rodada 1" in resp.json()["detail"]
    assert len(demo_client.get(BANCADA_IHQ, headers=cabecalho, params={"codigo": "IH-0003/26"}).json()["rodadas"]) == 1
