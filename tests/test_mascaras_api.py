"""Testes de API das máscaras de texto da macroscopia (M8, change add-macroscopy-text-masks)."""

import pytest

from src.helpers.mascara_helper import erros_marcacao, lacunas
from tests.test_macroscopia_api import CONCLUSAO, REGISTRO, formulario
from tests.test_macroscopia_api import clivado
from tests.test_reception_api import token


MASCARAS = "/api/ap/mascaras"
TEXTO = "Fragmento de {{tecido: pele | mucosa}} medindo {{tamanho}}, de cor {{cor}}. Mede {{tamanho}} no maior eixo."


def criar(client, **extra):
    corpo = {"nome": "Biópsia de pele", "tipoMaterial": "Pele", "texto": TEXTO, **extra}
    return client.post(MASCARAS, headers=token(client, "admin"), json=corpo)


def auditoria(client, acao: str) -> list[dict]:
    """Lida direto do banco: a consulta de auditoria da Recepção só lista recursos de caso."""
    import json
    import sqlite3

    banco = client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        linhas = conexao.execute(
            "SELECT categoria, recurso, dados_anteriores FROM audit_logs WHERE acao = ?", (acao,)
        ).fetchall()
    return [{"categoria": c, "recurso": r, "dadosAnteriores": json.loads(d) if d else None} for c, r, d in linhas]


# --- Lacunas ----------------------------------------------------------------------------

def test_lacunas_de_texto_e_de_opcoes_sem_repetir_nome():
    assert lacunas(TEXTO) == [
        {"nome": "tecido", "opcoes": ["pele", "mucosa"]},
        {"nome": "tamanho", "opcoes": []},
        {"nome": "cor", "opcoes": []},
    ]


@pytest.mark.parametrize("texto", ["Mede {{tamanho cm.", "Mede tamanho}} cm.", "Tecido {{tecido: }}.", "Vazio {{}}."])
def test_marcacao_mal_escrita(texto):
    assert erros_marcacao(texto)


# --- Cadastro ---------------------------------------------------------------------------

def test_coordenacao_cria_edita_e_desativa_com_auditoria_de_configuracao(client):
    resposta = criar(client)
    assert resposta.status_code == 201, resposta.text
    mascara = resposta.json()
    assert mascara["ativo"] is True and [item["nome"] for item in mascara["lacunas"]] == ["tecido", "tamanho", "cor"]

    alterada = client.put(f"{MASCARAS}/{mascara['id']}", headers=token(client, "admin"),
                          json={"nome": "Biópsia de pele", "tipoMaterial": "Pele", "texto": "Fragmento medindo {{tamanho}}."})
    assert alterada.status_code == 200 and alterada.json()["texto"] == "Fragmento medindo {{tamanho}}."
    desativada = client.patch(f"{MASCARAS}/{mascara['id']}/situacao", headers=token(client, "admin"), json={"ativo": False})
    assert desativada.status_code == 200 and desativada.json()["ativo"] is False

    assert [item["id"] for item in client.get(MASCARAS, headers=token(client, "admin")).json()] == [mascara["id"]]
    assert client.get("/api/ap/macroscopia/mascaras", headers=token(client, "macroscopia")).json() == []

    [registro] = auditoria(client, "MASCARA_ALTERADA")
    assert registro["categoria"] == "CONFIGURACAO" and registro["recurso"] == f"mascara_texto:{mascara['id']}"
    assert registro["dadosAnteriores"]["texto"] == TEXTO
    assert auditoria(client, "MASCARA_CRIADA") and auditoria(client, "MASCARA_DESATIVADA")


def test_validacoes_do_cadastro(client):
    assert criar(client, nome=" ").status_code == 422
    assert criar(client, texto="Mede {{tamanho cm.").status_code == 422
    assert criar(client).status_code == 201
    assert criar(client, nome="BIÓPSIA DE PELE", tipoMaterial="pele").status_code == 409
    assert criar(client, tipoMaterial="Mucosa gástrica").status_code == 201
    assert client.put(f"{MASCARAS}/999", headers=token(client, "admin"),
                      json={"nome": "x", "tipoMaterial": "x", "texto": "x"}).status_code == 404


def test_desativada_nao_e_editada_ate_reativar(client):
    mascara = criar(client).json()
    client.patch(f"{MASCARAS}/{mascara['id']}/situacao", headers=token(client, "admin"), json={"ativo": False})
    corpo = {"nome": "Biópsia de pele", "tipoMaterial": "Pele", "texto": "Outro."}
    assert client.put(f"{MASCARAS}/{mascara['id']}", headers=token(client, "admin"), json=corpo).status_code == 409
    reativada = client.patch(f"{MASCARAS}/{mascara['id']}/situacao", headers=token(client, "admin"), json={"ativo": True})
    assert reativada.json()["ativo"] is True


@pytest.mark.parametrize("usuario", ["macroscopia", "residente", "patologista", "recepcionista"])
def test_cadastro_exige_mascaras_gerenciar(client, usuario):
    assert client.get(MASCARAS, headers=token(client, usuario)).status_code == 403
    assert client.post(MASCARAS, headers=token(client, usuario),
                       json={"nome": "x", "tipoMaterial": "x", "texto": "x"}).status_code == 403


def test_bancada_lista_ativas_mas_nao_e_aberta_a_recepcao(client):
    criar(client)
    assert len(client.get("/api/ap/macroscopia/mascaras", headers=token(client, "residente")).json()) == 1
    assert client.get("/api/ap/macroscopia/mascaras", headers=token(client, "recepcionista")).status_code == 403


def test_falha_na_auditoria_nao_grava_a_mascara(client, monkeypatch):
    async def falhar(*args, **kwargs):
        raise RuntimeError("auditoria indisponível")

    with monkeypatch.context() as patch, pytest.raises(RuntimeError):
        patch.setattr("src.controllers.mascara_controller.registrar_auditoria", falhar)
        criar(client)
    assert client.get(MASCARAS, headers=token(client, "admin")).json() == []


# --- Uso no registro --------------------------------------------------------------------

def test_registro_guarda_referencia_e_texto_copiado_nao_muda_com_a_mascara(client):
    mascara = criar(client).json()
    numero = clivado(client)
    entrada = formulario(numero)
    entrada["descricoesAmostras"][0].update({"texto": "Fragmento de pele medindo 1 cm, de cor parda.", "mascaraTextoId": mascara["id"]})
    rascunho = client.put(REGISTRO, headers=token(client, "macroscopia"), json=entrada)
    assert rascunho.status_code == 200, rascunho.text
    assert rascunho.json()["descricoesAmostras"][0]["mascaraTextoId"] == mascara["id"]

    client.put(f"{MASCARAS}/{mascara['id']}", headers=token(client, "admin"),
               json={"nome": "Biópsia de pele", "tipoMaterial": "Pele", "texto": "Texto novo {{x}}."})
    bancada = client.get(REGISTRO, headers=token(client, "macroscopia"), params={"numero": numero}).json()
    assert bancada["registro"]["descricoesAmostras"][0]["texto"] == "Fragmento de pele medindo 1 cm, de cor parda."


def test_lacuna_nao_preenchida_impede_a_conclusao(client):
    numero = clivado(client)
    entrada = formulario(numero)
    entrada["descricoesAmostras"][0]["texto"] = "Fragmento medindo {{tamanho}}."
    resposta = client.post(CONCLUSAO, headers=token(client, "macroscopia"), json=entrada)
    assert resposta.status_code == 422 and "Preencha as lacunas da máscara" in resposta.json()["detail"]
    entrada = formulario(numero, textoLaudo="Laudo com {{tamanho}} pendente.")
    resposta = client.post(CONCLUSAO, headers=token(client, "macroscopia"), json=entrada)
    assert resposta.status_code == 422 and "texto do laudo" in resposta.json()["detail"]

