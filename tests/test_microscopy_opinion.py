"""Parecer preliminar, revisão e conclusão do caso HP (add-microscopy-opinion-review).

Os casos percorrem o fluxo real (Recepção → Macroscopia → Processamento) até a Microscopia.
"""

import sqlite3
from datetime import datetime, timezone

import pytest

from src.auth.authorization import Perfil, Permissao, resolver_permissoes
from tests.test_fluxo_feliz_macroscopia import (
    CHEGADA_MACRO,
    acoes_auditadas,
    caso,
    macroscopia_completa,
    processamento_completo,
)
from tests.test_macroscopia_api import REGISTRO, receber_hp
from tests.test_reception_api import token

PARECER = "/api/ap/microscopia/parecer"
ENVIO = "/api/ap/microscopia/parecer/envio"
DEVOLUCAO = "/api/ap/microscopia/parecer/devolucao"
APROVACAO = "/api/ap/microscopia/parecer/aprovacao"
FILA_APROVACAO = "/api/ap/microscopia/aprovacao/fila"
FILA_MICROSCOPIA = "/api/ap/microscopia/fila"
RESUMO_PAINEL = "/api/ap/painel/resumo"
TEXTO = "Fragmentos de mucosa gástrica com gastrite crônica moderada, sem atipias."


def caso_em_microscopia(client) -> str:
    """Leva o HP 7712340 pelo fluxo real até EM_MICROSCOPIA e retorna o número interno."""
    numero = receber_hp(client, "7712340:HP")
    chegada = client.post(CHEGADA_MACRO, headers=token(client, "macroscopia"), json={"codigo": "7712340002"})
    assert chegada.status_code == 200, chegada.text
    macroscopia_completa(client, numero)
    bancada = client.get(REGISTRO, headers=token(client, "macroscopia"), params={"numero": numero}).json()
    final = processamento_completo(client, numero, bancada["cassetes"][0]["codigo"])
    assert final["caso"]["status"] == "EM_MICROSCOPIA"
    return numero


def salvar(client, numero: str, texto: str, usuario: str = "residente"):
    return client.put(PARECER, headers=token(client, usuario), json={"numeroInterno": numero, "texto": texto})


def enviar(client, numero: str, texto: str | None = TEXTO, usuario: str = "residente"):
    corpo = {"numeroInterno": numero} if texto is None else {"numeroInterno": numero, "texto": texto}
    return client.post(ENVIO, headers=token(client, usuario), json=corpo)


def devolver(client, numero: str, motivo: str = "Descrever a extensão da metaplasia.", usuario: str = "patologista"):
    return client.post(DEVOLUCAO, headers=token(client, usuario), json={"numeroInterno": numero, "motivo": motivo})


def aprovar(client, numero: str, usuario: str = "patologista"):
    return client.post(APROVACAO, headers=token(client, usuario), json={"numeroInterno": numero})


def ocorrencias(client, numero: str) -> list[dict]:
    """Ocorrências do caso lidas direto de `ap_casos_etapa`, em ordem de sequência."""
    banco = client.app.state.app_db.engine.url.database
    with sqlite3.connect(banco) as conexao:
        linhas = conexao.execute(
            "SELECT etapa, status, concluida_em FROM ap_casos_etapa WHERE caso_numero = ? ORDER BY sequencia",
            (numero,),
        ).fetchall()
    return [{"etapa": etapa, "status": status, "concluidaEm": concluida} for etapa, status, concluida in linhas]


def eventos(client, numero: str) -> list[str]:
    """Códigos dos eventos da linha do tempo do caso."""
    return [item["evento"] for item in caso(client, numero)["historico"]]


def ultima(ocorrencias_caso: list[dict], etapa: str) -> dict:
    """Ocorrência mais recente da etapa."""
    return [item for item in ocorrencias_caso if item["etapa"] == etapa][-1]


# --- Permissões --------------------------------------------------------------------------------

def test_catalogo_parecer_so_residente_e_revisao_so_patologista():
    for perfil in Perfil:
        permissoes = resolver_permissoes([perfil.value])
        assert (Permissao.MICROSCOPIA_REGISTRAR_PARECER.value in permissoes) == (perfil is Perfil.MEDICO_RESIDENTE), perfil
        assert (Permissao.MICROSCOPIA_REVISAR_PARECER.value in permissoes) == (perfil is Perfil.PATOLOGISTA_PRECEPTOR), perfil
    combinado = resolver_permissoes([Perfil.RECEPCIONISTA.value, Perfil.COORDENACAO_ADMINISTRADOR.value])
    assert Permissao.MICROSCOPIA_REVISAR_PARECER.value not in combinado


def test_acoes_exigem_autenticacao(client):
    for metodo, rota in (("put", PARECER), ("post", ENVIO), ("post", DEVOLUCAO), ("post", APROVACAO)):
        assert getattr(client, metodo)(rota, json={"numeroInterno": "HP-0001/26"}).status_code == 401
    assert client.get(PARECER, params={"numero": "HP-0001/26"}).status_code == 401
    assert client.get(FILA_APROVACAO).status_code == 401


# --- Rascunho e envio --------------------------------------------------------------------------

def test_rascunho_salva_e_recupera_mesmo_incompleto(client):
    numero = caso_em_microscopia(client)
    assert salvar(client, numero, "").status_code == 200
    resposta = salvar(client, numero, "Fragmentos de mucosa")
    assert resposta.status_code == 200, resposta.text
    recuperado = client.get(PARECER, headers=token(client, "residente"), params={"numero": numero}).json()
    assert recuperado["atual"]["texto"] == "Fragmentos de mucosa"
    assert recuperado["atual"]["status"] == "RASCUNHO" and recuperado["atual"]["versao"] == 1
    assert recuperado["caso"]["status"] == "EM_MICROSCOPIA"
    # O primeiro rascunho inicia a etapa; o caso não avança.
    assert ultima(ocorrencias(client, numero), "MICROSCOPIA")["status"] == "EM_ANDAMENTO"
    assert "PARECER_RASCUNHO_SALVO" in acoes_auditadas(client, numero)


@pytest.mark.parametrize("texto", ["", "   \n  "])
def test_envio_vazio_e_recusado_sem_avancar(client, texto):
    numero = caso_em_microscopia(client)
    resposta = enviar(client, numero, texto)
    assert resposta.status_code == 422
    assert client.get(PARECER, headers=token(client, "residente"), params={"numero": numero}).json()["caso"]["status"] == "EM_MICROSCOPIA"


def test_envio_fora_da_microscopia_recebe_409(client):
    numero = receber_hp(client, "7712340:HP")
    resposta = enviar(client, numero)
    assert resposta.status_code == 409
    assert "EM_MICROSCOPIA" in resposta.json()["detail"]
    assert salvar(client, numero, "texto").status_code == 409


def test_envio_conclui_microscopia_e_abre_aprovacao(client):
    numero = caso_em_microscopia(client)
    resposta = enviar(client, numero)
    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    assert corpo["caso"]["status"] == "AGUARDANDO_APROVACAO" and corpo["caso"]["etapaAtual"] == "APROVACAO"
    parecer = corpo["atual"]
    assert parecer["status"] == "EM_REVISAO" and parecer["texto"] == TEXTO
    assert parecer["autor"]["login"] == "residente" and parecer["registradoEm"]

    etapas = ocorrencias(client, numero)
    assert ultima(etapas, "MICROSCOPIA")["status"] == "CONCLUIDA"
    assert ultima(etapas, "APROVACAO")["status"] == "PENDENTE"
    assert "PARECER_ENVIADO" in acoes_auditadas(client, numero)
    assert "PARECER_ENVIADO" in eventos(client, numero)

    assert [item["numeroInterno"] for item in client.get(FILA_APROVACAO, headers=token(client, "patologista")).json()] == [numero]
    assert numero not in [item["numeroInterno"] for item in client.get(FILA_MICROSCOPIA, headers=token(client, "residente")).json()]
    # Já enviado: não reenvia nem edita.
    assert enviar(client, numero).status_code == 409
    assert salvar(client, numero, "outro texto").status_code == 409


def test_fila_de_aprovacao_so_para_o_patologista(client):
    for usuario in ("residente", "admin", "recepcao-coordenacao"):
        assert client.get(FILA_APROVACAO, headers=token(client, usuario)).status_code == 403


# --- Revisão -----------------------------------------------------------------------------------

def test_residente_nao_aprova_nem_devolve(client):
    numero = caso_em_microscopia(client)
    enviar(client, numero)
    assert aprovar(client, numero, "residente").status_code == 403
    assert devolver(client, numero, usuario="residente").status_code == 403


@pytest.mark.parametrize("usuario", ["admin", "recepcao-coordenacao"])
def test_administrador_e_perfil_combinado_recebem_403(client, usuario):
    numero = caso_em_microscopia(client)
    enviar(client, numero)
    assert aprovar(client, numero, usuario).status_code == 403
    assert devolver(client, numero, usuario=usuario).status_code == 403
    assert client.get(PARECER, headers=token(client, "admin"), params={"numero": numero}).json()["caso"]["status"] == "AGUARDANDO_APROVACAO"


@pytest.mark.parametrize("motivo", ["", "   "])
def test_devolucao_sem_motivo_recebe_422(client, motivo):
    numero = caso_em_microscopia(client)
    enviar(client, numero)
    assert devolver(client, numero, motivo).status_code == 422


def test_devolucao_reabre_a_microscopia_e_preserva_a_versao(client):
    numero = caso_em_microscopia(client)
    enviar(client, numero)
    resposta = devolver(client, numero)
    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    assert corpo["caso"]["status"] == "EM_MICROSCOPIA" and corpo["caso"]["etapaAtual"] == "MICROSCOPIA"
    devolvida = corpo["atual"]
    assert devolvida["status"] == "DEVOLVIDO" and devolvida["texto"] == TEXTO
    assert devolvida["motivoDevolucao"] == "Descrever a extensão da metaplasia."
    assert devolvida["revisadoPor"]["login"] == "patologista" and devolvida["revisadoEm"]

    etapas = ocorrencias(client, numero)
    assert ultima(etapas, "APROVACAO")["status"] == "CONCLUIDA"
    assert ultima(etapas, "MICROSCOPIA")["status"] == "PENDENTE"
    assert len([item for item in etapas if item["etapa"] == "MICROSCOPIA"]) == 2
    assert "PARECER_DEVOLVIDO" in acoes_auditadas(client, numero)
    assert numero in [item["numeroInterno"] for item in client.get(FILA_MICROSCOPIA, headers=token(client, "residente")).json()]
    # Já devolvido: nova revisão só depois do reenvio.
    assert aprovar(client, numero).status_code == 409


def test_reenvio_cria_versao_2_e_substitui_a_1(client):
    numero = caso_em_microscopia(client)
    v1 = enviar(client, numero).json()["atual"]
    devolver(client, numero)
    resposta = enviar(client, numero, TEXTO + " Metaplasia intestinal focal.")
    assert resposta.status_code == 200, resposta.text
    versoes = resposta.json()["versoes"]
    assert [(item["versao"], item["status"]) for item in versoes] == [(1, "SUBSTITUIDO"), (2, "EM_REVISAO")]
    assert versoes[1]["versaoAnteriorId"] == v1["id"]
    assert versoes[0]["motivoDevolucao"] == "Descrever a extensão da metaplasia."
    assert resposta.json()["caso"]["status"] == "AGUARDANDO_APROVACAO"


def test_aprovacao_conclui_o_caso(client):
    numero = caso_em_microscopia(client)
    enviar(client, numero)
    resposta = aprovar(client, numero)
    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    assert corpo["caso"]["status"] == "LAUDO_CONCLUIDO" and corpo["caso"]["etapaAtual"] == "ARQUIVO"
    assert corpo["atual"]["status"] == "APROVADO" and corpo["atual"]["revisadoPor"]["login"] == "patologista"
    assert corpo["atual"]["revisadoEm"]

    etapas = ocorrencias(client, numero)
    aprovacao = ultima(etapas, "APROVACAO")
    assert aprovacao["status"] == "CONCLUIDA" and aprovacao["concluidaEm"]
    assert ultima(etapas, "ARQUIVO")["status"] == "PENDENTE"
    assert "LAUDO_CONCLUIDO" in acoes_auditadas(client, numero)
    assert "LAUDO_CONCLUIDO" in eventos(client, numero)
    assert client.get(FILA_APROVACAO, headers=token(client, "patologista")).json() == []
    # Transição repetida.
    assert aprovar(client, numero).status_code == 409
    assert devolver(client, numero).status_code == 409


# --- Integração com o Painel da Coordenação ----------------------------------------------------

FIXO = datetime(2026, 12, 10, 15, 0, tzinfo=timezone.utc)  # 12h em Recife


class RelogioFixo(datetime):
    """`datetime.now()` fixo para o controller do painel; o resto do comportamento é o do datetime."""

    @classmethod
    def now(cls, tz=None):
        return FIXO if tz is None else FIXO.astimezone(tz)


def test_painel_conta_o_caso_aprovado_como_concluido_hoje(client, monkeypatch):
    numero = caso_em_microscopia(client)
    enviar(client, numero)
    # A aprovação e o painel usam o mesmo relógio fixo: o teste não depende da hora em que roda.
    monkeypatch.setattr("src.controllers.parecer_controller.agora_iso", lambda: FIXO.isoformat())
    monkeypatch.setattr("src.controllers.painel_controller.datetime", RelogioFixo)
    assert aprovar(client, numero).status_code == 200

    resposta = client.get(RESUMO_PAINEL, headers=token(client, "admin"))
    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    assert corpo["totais"]["concluidosHoje"] == 1
    etapas = {linha["etapa"]: linha for linha in corpo["etapas"]}
    assert etapas["APROVACAO"]["ativos"] == 0
    assert etapas["ARQUIVO"]["ativos"] == 1
