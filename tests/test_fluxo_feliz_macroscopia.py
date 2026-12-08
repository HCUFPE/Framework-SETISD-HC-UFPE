"""Fluxo de ponta a ponta do HP: Recepção → Macroscopia → cassetes → Processamento → Microscopia.

Atende ao pedido do HC em 04/12 (o fluxo feliz completo antes da apresentação) e confere,
no fluxo inteiro, os requisitos mínimos do HC (HC5): RF008 (etapas por tipo), RF009 (registro
com data/hora e responsável), RF010 (filas com urgência no topo e encaminhamento), RF011/RF012
(não conformidade e retorno), RF014/RF015/RF016 (laudo da macro, máscara e texto para copiar),
RF018 (consulta e histórico), RNF002 (auditoria), RNF004 (histórico imutável) e RNF005 (versão).
"""

from datetime import datetime

from tests.test_macroscopia_api import CASSETES, CONCLUSAO, REGISTRO, eventos, formulario, ocorrencias, receber_hp
from tests.test_reception_api import receber, token


FILA_MACRO = "/api/ap/macroscopia/fila"
CHEGADA_MACRO = "/api/ap/macroscopia/chegadas"
FILA_PROC = "/api/ap/processamento/fila"
CHEGADA_PROC = "/api/ap/processamento/chegadas"
BANCADA_PROC = "/api/ap/processamento/bancada"
SUGERIDAS = "/api/ap/processamento/laminas/sugeridas"
CONCLUIR_PROC = "/api/ap/processamento/conclusao"
NC = "/api/ap/macroscopia/nao-conformidades"
VERSOES = "/api/ap/macroscopia/laudo/versoes"


def numeros(client, rota: str, usuario: str) -> list[str]:
    resposta = client.get(rota, headers=token(client, usuario))
    assert resposta.status_code == 200, resposta.text
    return [item["numeroInterno"] for item in resposta.json()]


def caso(client, numero: str, usuario: str = "recepcionista") -> dict:
    resposta = client.get(f"/api/ap/casos/{numero}", headers=token(client, usuario))
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


def acoes_auditadas(client, numero: str) -> list[str]:
    auditoria = client.get("/api/ap/auditoria", headers=token(client, "admin")).json()
    return [item["acao"] for item in auditoria if item["recurso"] == f"caso_ap:{numero}"]


def macroscopia_completa(client, numero: str, usuario: str = "residente", **extra) -> dict:
    """Cliva (A: amostra 2 com “Vários”; B: amostra 3 com Giemsa) e conclui a macro."""
    cabecalho = token(client, "macroscopia")
    cassetes = client.post(f"{CASSETES}/por-amostra", headers=cabecalho, json={"numeroInterno": numero}).json()["cassetes"]
    assert [item["rotulo"] for item in cassetes] == ["A", "B"]
    a, b = cassetes
    for cassete, campos in ((a, {"fragmentosVarios": True}), (b, {"quantidadeFragmentos": 2, "coloracoesEspeciais": ["GIEMSA"]})):
        resposta = client.put(CASSETES, headers=cabecalho, json={
            "numeroInterno": numero, "codigo": cassete["codigo"], "rotulo": cassete["rotulo"],
            "descricao": cassete["descricao"], **campos,
        })
        assert resposta.status_code == 200, resposta.text
    resposta = client.post(CONCLUSAO, headers=token(client, usuario), json=formulario(numero, **extra))
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


def processamento_completo(client, numero: str, leitura: str) -> dict:
    cabecalho = token(client, "processamento")
    chegada = client.post(CHEGADA_PROC, headers=cabecalho, json={"codigo": leitura})
    assert chegada.status_code == 200, chegada.text
    sugeridas = client.post(SUGERIDAS, headers=cabecalho, json={"numeroInterno": numero})
    assert sugeridas.status_code == 200, sugeridas.text
    resposta = client.post(CONCLUIR_PROC, headers=cabecalho, json={"numeroInterno": numero})
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


# --- 1. Fluxo feliz completo --------------------------------------------------------------

def test_fluxo_feliz_hp_urgente_da_recepcao_a_fila_da_microscopia(client):
    # Recepção (RF004): HP urgente e um HP comum recebido antes dele.
    comum = receber_hp(client, "7712390:HP")
    numero = receber_hp(client, "7712340:HP", urgente=True)

    # RF010: o urgente aparece no topo da fila da Macroscopia, mesmo recebido depois.
    assert numeros(client, FILA_MACRO, "macroscopia")[:2] == [numero, comum]

    # Chegada pela etiqueta do AGHU (7 dígitos da solicitação + amostra), como na pistola.
    chegada = client.post(CHEGADA_MACRO, headers=token(client, "macroscopia"), json={"codigo": "7712340002"})
    assert chegada.status_code == 200, chegada.text
    assert chegada.json()["caso"]["numeroInterno"] == numero and chegada.json()["caso"]["status"] == "EM_MACROSCOPIA"

    # RF015: máscara da coordenação usada na descrição da amostra 2, já preenchida.
    mascara = client.post("/api/ap/mascaras", headers=token(client, "admin"), json={
        "nome": "Biópsia de pele", "tipoMaterial": "Pele", "texto": "Fragmento de pele medindo {{tamanho}}.",
    })
    assert mascara.status_code in (200, 201), mascara.text
    lista = client.get("/api/ap/macroscopia/mascaras", headers=token(client, "macroscopia"))
    assert lista.status_code == 200 and any(item["id"] == mascara.json()["id"] for item in lista.json())
    descricoes = formulario(numero)["descricoesAmostras"]
    descricoes[0].update({"texto": "Fragmento de pele medindo 1,0 x 0,5 cm.", "mascaraTextoId": mascara.json()["id"]})

    # RF014/RF016: a conclusão grava o laudo com o número interno no topo, pronto para copiar.
    concluida = macroscopia_completa(client, numero, descricoesAmostras=descricoes)
    laudo = concluida["registro"]["descricaoMacroscopica"]
    assert laudo.startswith(f"{numero}\n\nAmostra 2") and "1,0 x 0,5 cm" in laudo and "{{" not in laudo
    assert concluida["caso"]["status"] == "EM_PROCESSAMENTO"

    # RF010: sai da fila da macro e entra no topo da fila do Processamento.
    assert numero not in numeros(client, FILA_MACRO, "macroscopia")
    assert numeros(client, FILA_PROC, "processamento")[0] == numero

    # O técnico lê o código do cassete B; a sugestão gera H&E por cassete e Giemsa no B.
    bancada = client.get(REGISTRO, headers=token(client, "macroscopia"), params={"numero": numero}).json()
    cassete_b = next(item for item in bancada["cassetes"] if item["rotulo"] == "B")
    final = processamento_completo(client, numero, cassete_b["codigo"])
    assert sorted((item["rotulo"], item["coloracao"]) for item in final["laminas"]) == [
        ("A.1", "HE"), ("B.1", "HE"), ("B.2", "GIEMSA"),
    ]
    assert final["caso"]["status"] == "EM_MICROSCOPIA" and final["caso"]["etapaAtual"] == "MICROSCOPIA"
    assert numero not in numeros(client, FILA_PROC, "processamento")

    # RF008/RF009: só as etapas do HP, na ordem, cada uma fechada antes da seguinte.
    assert ocorrencias(client, numero) == [
        ("RECEPCAO", 1, "CONCLUIDA"), ("MACROSCOPIA", 2, "CONCLUIDA"),
        ("PROCESSAMENTO", 3, "CONCLUIDA"), ("MICROSCOPIA", 4, "PENDENTE"),
    ]

    # RF018/RNF004: histórico completo, em ordem, sempre com usuário e data/hora.
    detalhe = caso(client, numero)
    historico = detalhe["historico"]
    momentos = [datetime.fromisoformat(item["ocorridoEm"]) for item in historico]
    assert momentos == sorted(momentos)
    assert all(item["usuario"] and item["usuario"].get("login") for item in historico)
    tipos = [item["evento"] for item in historico]
    for evento in ("MACROSCOPIA_CONCLUIDA", "PROCESSAMENTO_CONCLUIDO"):
        assert tipos.count(evento) == 1
    assert tipos.index("MACROSCOPIA_CONCLUIDA") < tipos.index("PROCESSAMENTO_CONCLUIDO")
    assert {item["etapa"] for item in detalhe["registros"]} >= {"MACROSCOPIA", "PROCESSAMENTO"}

    # RF018: a consulta acha o caso pelo número, prontuário e nome, já na Microscopia.
    solicitacao = detalhe["solicitacao"]
    for termo in (numero, solicitacao["prontuario"], solicitacao["nomePaciente"]):
        achados = client.get("/api/ap/casos/busca", headers=token(client, "recepcionista"), params={"termo": termo}).json()
        assert any(item["numeroInterno"] == numero and item["status"] == "EM_MICROSCOPIA" for item in achados["itens"]), achados

    # RNF002: cada passagem auditada no recurso do caso.
    acoes = acoes_auditadas(client, numero)
    for acao in ("MACROSCOPIA_CHEGADA", "MACROSCOPIA_CONCLUIDA", "PROCESSAMENTO_CONCLUIDO"):
        assert acao in acoes, acoes


def test_correcao_do_laudo_na_microscopia_nao_move_o_caso(client):
    numero = receber_hp(client, "7712340:HP")
    client.post(CHEGADA_MACRO, headers=token(client, "macroscopia"), json={"codigo": numero})
    macroscopia_completa(client, numero)
    processamento_completo(client, numero, numero)
    antes = ocorrencias(client, numero)

    resposta = client.post(VERSOES, headers=token(client, "patologista"), json={
        "numeroInterno": numero, "texto": f"{numero}\n\nTexto corrigido pelo staff.", "motivo": "Medida trocada",
        "versaoVigente": 1,
    })
    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["vigente"]["versao"] == 2
    assert ocorrencias(client, numero) == antes
    assert caso(client, numero)["status"] == "EM_MICROSCOPIA"


# --- 2. Fluxo com retorno por erro (RF011/RF012) --------------------------------------------

def test_devolucao_regularizada_retoma_o_fluxo_ate_a_microscopia(client):
    numero = receber_hp(client, "7712340:HP")
    client.post(CHEGADA_MACRO, headers=token(client, "macroscopia"), json={"codigo": numero})
    rascunho = client.put(REGISTRO, headers=token(client, "macroscopia"), json=formulario(numero))
    assert rascunho.status_code == 200, rascunho.text

    nc = client.post(NC, headers=token(client, "macroscopia"), json={
        "numeroInterno": numero, "tipo": "QUANTIDADE_FRASCOS_DIVERGENTE", "macroSalvaNoAghu": False,
    })
    assert nc.status_code == 200 and nc.json()["desfecho"] == "DEVOLVER_RECEPCAO", nc.text
    # Devolvido: some das duas filas e não é aceito no Processamento.
    assert numero not in numeros(client, FILA_MACRO, "macroscopia")
    assert client.post(CHEGADA_PROC, headers=token(client, "processamento"), json={"codigo": numero}).status_code >= 400

    devolucao = nc.json()["devolucao"]["id"]
    reaberta = client.patch(f"/api/ap/devolucoes/{devolucao}/situacao", headers=token(client, "recepcionista"),
                            json={"situacao": "NOVA_AMOSTRA_RECEBIDA"})
    assert reaberta.status_code == 200, reaberta.text
    assert numero in numeros(client, FILA_MACRO, "macroscopia")

    # Retomada (decisão de 08/12): a amostra é nova, então a bancada abre sem rascunho e sem cassetes.
    chegada = client.post(CHEGADA_MACRO, headers=token(client, "macroscopia"), json={"codigo": numero})
    assert chegada.status_code == 200, chegada.text
    bancada = client.get(REGISTRO, headers=token(client, "macroscopia"), params={"numero": numero}).json()
    assert bancada["editavel"] is True and bancada["registro"] is None and bancada["cassetes"] == []
    macroscopia_completa(client, numero)
    final = processamento_completo(client, numero, numero)
    assert final["caso"]["status"] == "EM_MICROSCOPIA"

    etapas = ocorrencias(client, numero)
    assert etapas[0] == ("RECEPCAO", 1, "CONCLUIDA")
    assert ("MACROSCOPIA", 2, "DISPENSADA") in etapas
    assert [linha for linha in etapas if linha[2] in ("PENDENTE", "EM_ANDAMENTO")] == [("MICROSCOPIA", etapas[-1][1], "PENDENTE")]
    tipos = [item["evento"] for item in caso(client, numero)["historico"]]
    assert "NAO_CONFORMIDADE" in tipos and tipos.count("MACROSCOPIA_CONCLUIDA") == 1


def test_exame_cancelado_na_bancada_nao_segue_para_nenhuma_fila(client):
    numero = receber_hp(client, "7712340:HP")
    client.post(CHEGADA_MACRO, headers=token(client, "macroscopia"), json={"codigo": numero})
    nc = client.post(NC, headers=token(client, "macroscopia"), json={
        "numeroInterno": numero, "tipo": "OUTROS", "descricao": "Peça trocada", "macroSalvaNoAghu": True,
    })
    assert nc.status_code == 200 and nc.json()["caso"]["status"] == "CANCELADO", nc.text
    assert numero not in numeros(client, FILA_MACRO, "macroscopia")
    assert numero not in numeros(client, FILA_PROC, "processamento")
    assert client.post(CHEGADA_MACRO, headers=token(client, "macroscopia"), json={"codigo": numero}).status_code >= 400
    assert client.post(CONCLUSAO, headers=token(client, "macroscopia"), json=formulario(numero)).status_code >= 400


# --- 3. RF008: só o HP passa pela Macroscopia ---------------------------------------------

def test_citologia_nao_entra_na_fila_da_macroscopia(client):
    cg = receber(client, "7712301:CG", "CG")["numeroInterno"]
    hp = receber_hp(client, "7712301:HP")
    fila = numeros(client, FILA_MACRO, "macroscopia")
    assert hp in fila and cg not in fila
    assert client.post(CHEGADA_MACRO, headers=token(client, "macroscopia"), json={"codigo": cg}).status_code >= 400


# --- 4. RNF005: edição concorrente na bancada ----------------------------------------------

def test_dois_profissionais_no_mesmo_rascunho_um_recebe_409_e_nada_se_perde(client):
    numero = receber_hp(client, "7712340:HP")
    client.post(CHEGADA_MACRO, headers=token(client, "macroscopia"), json={"codigo": numero})
    primeiro = client.put(REGISTRO, headers=token(client, "macroscopia"), json=formulario(numero, tipoMaterial="Pele"))
    assert primeiro.status_code == 200, primeiro.text
    atrasado = client.put(REGISTRO, headers=token(client, "residente"), json=formulario(numero, tipoMaterial="Mucosa"))
    assert atrasado.status_code == 409
    # Com a clivagem pronta, o residente não conclui com a versão velha; com a atual, conclui.
    cabecalho = token(client, "macroscopia")
    for cassete in client.post(f"{CASSETES}/por-amostra", headers=cabecalho, json={"numeroInterno": numero}).json()["cassetes"]:
        client.put(CASSETES, headers=cabecalho, json={
            "numeroInterno": numero, "codigo": cassete["codigo"], "rotulo": cassete["rotulo"],
            "quantidadeFragmentos": 1, "descricao": cassete["descricao"],
        })
    velha = client.post(CONCLUSAO, headers=token(client, "residente"), json=formulario(numero))
    assert velha.status_code == 409, velha.text
    versao = client.get(REGISTRO, headers=token(client, "residente"), params={"numero": numero}).json()["registro"]["versao"]
    concluida = macroscopia_completa(client, numero, versao=versao)
    assert concluida["registro"]["tipoMaterial"] == "Pele"


# --- 5. Demonstração: o caso a usar na apresentação -----------------------------------------

def test_demo_hp_0009_percorre_o_fluxo_ate_a_microscopia(demo_client):
    """HP-0009/26 já está EM_ANDAMENTO na bancada da demo e é o caso indicado para a apresentação."""
    numero = "HP-0009/26"
    cabecalho = token(demo_client, "macroscopia")
    bancada = demo_client.get(REGISTRO, headers=cabecalho, params={"numero": numero}).json()
    [amostra] = bancada["amostras"]
    if not bancada["cassetes"]:
        demo_client.post(f"{CASSETES}/por-amostra", headers=cabecalho, json={"numeroInterno": numero})
    for cassete in demo_client.get(REGISTRO, headers=cabecalho, params={"numero": numero}).json()["cassetes"]:
        resposta = demo_client.put(CASSETES, headers=cabecalho, json={
            "numeroInterno": numero, "codigo": cassete["codigo"], "rotulo": cassete["rotulo"],
            "quantidadeFragmentos": 3, "descricao": cassete["descricao"],
        })
        assert resposta.status_code == 200, resposta.text
    registro = bancada.get("registro") or {}
    resposta = demo_client.post(CONCLUSAO, headers=token(demo_client, "residente"), json={
        "numeroInterno": numero, "versao": registro.get("versao", 0), "tipoMaterial": "Estômago",
        "descricoesAmostras": [{"codigoAmostra": amostra["codigoAmostra"], "texto": "Três fragmentos de mucosa gástrica."}],
        "sobraEmFixador": False, "rotaProcessamento": "HISTOTECNICO",
    })
    assert resposta.status_code == 200, resposta.text
    final = processamento_completo(demo_client, numero, numero)
    assert final["caso"]["status"] == "EM_MICROSCOPIA"
    assert numero not in numeros(demo_client, FILA_MACRO, "macroscopia")
