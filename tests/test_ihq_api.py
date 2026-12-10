"""Testes da fundação de IHQ, módulo de documentos, RBAC e normalização de legados (IHQ-0001/0011)."""

import asyncio
import hashlib
import json
from pathlib import Path
import sqlite3

from alembic import command
from alembic.config import Config
import pytest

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
    assert Permissao.IHQ_GERENCIAR_CATALOGOS.value not in permissoes_ihq

    permissoes_admin = set(resolver_permissoes([Perfil.COORDENACAO_ADMINISTRADOR.value]))
    assert {
        Permissao.IHQ_GERENCIAR_CATALOGOS.value,
        Permissao.DOCUMENTOS_CONSULTAR.value,
    } <= permissoes_admin
    assert Permissao.IHQ_REGISTRAR.value not in permissoes_admin
    assert Permissao.IHQ_CONCLUIR.value not in permissoes_admin

    for perfil_medico in (Perfil.MEDICO_RESIDENTE, Perfil.PATOLOGISTA_PRECEPTOR):
        permissoes_medico = set(resolver_permissoes([perfil_medico.value]))
        assert Permissao.DOCUMENTOS_CONSULTAR.value in permissoes_medico
        assert not (
            {
                Permissao.IHQ_REGISTRAR.value,
                Permissao.IHQ_CONCLUIR.value,
                Permissao.IHQ_GERENCIAR_CATALOGOS.value,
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
                Permissao.IHQ_GERENCIAR_CATALOGOS.value,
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
