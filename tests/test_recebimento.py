# tests/test_recebimento.py
"""
Testes da Recepção (UC001 a UC008): lista, conferência, recebimento do exame inteiro,
nº interno, não conformidade e impressões.

Usam somente data/solicitacoes_aghu_exemplo.csv, com dados inventados no layout da view real.
"""
import asyncio
import csv
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import pytest
import pytest_asyncio
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, update

from src.auth.auth import auth_handler
from src.controllers import recebimento_controller
from src.dependencies import _get_solicitacao_csv_provider
from src.helpers.etiqueta_helper import (
    interpretar_codigo_lido,
    interpretar_etiqueta_interna,
    montar_codigo_etiqueta,
)
from src.main import app
from src.models.audit_log import AuditLog
from src.models.exame import (
    Amostra,
    BANCADAS_INICIAIS,
    BancadaLaboratorio,
    ConferenciaAmostra,
    Exame,
    Impressao,
    MOTIVO_OUTRA,
    MOTIVOS_INICIAIS,
    NaoConformidade,
    PROCEDIMENTOS_HP_INICIAIS,
    SequenciaNumeroInterno,
    StatusItemAghu,
    formatar_numero_interno,
)
from src.providers.implementations.solicitacao_csv_provider import SolicitacaoCsvProvider
from src.providers.implementations.solicitacao_mapeamento import (
    COLUNAS_VIEW,
    converter_data,
    limpar_texto,
    limpar_texto_com_linhas,
    montar_solicitacao,
)
from src.providers.implementations.solicitacao_postgres_provider import SolicitacaoPostgresProvider
from src.providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface
from src.resources.database import Base, DatabaseManager, get_app_db_session

pytestmark = pytest.mark.asyncio

USUARIO = "recepcao.teste"
BASE = "/api/recebimento"
URL = f"{BASE}/solicitacoes"
CSV_EXEMPLO = Path(__file__).parent.parent / "data" / "solicitacoes_aghu_exemplo.csv"

CODIGO_6_DIGITOS = "100123"  # HPDER: sequência própria (HD).
SO_HP = "9000101"
HP_TRES_AMOSTRAS = "9000102"
CG_LIQUIDO = "9000103"
CCV = "9000104"
CO = "9000105"
IHQ = "9000106"
CITO_SEM_DESCRICAO = "9000107"
CO_E_HP = "9000108"
TRES_BANCADAS = "9000109"
STATUS_MISTOS = "9000110"
EXTERNO_SEM_PRONTUARIO = "9000111"
EXTERNO_COM_PRONTUARIO = "9000112"
COM_LACUNAS = "9000113"
DUAS_SIGLAS_NO_HP = "9000114"
SEM_PRONTUARIO_FORA_DE_EXTERNO = "9000123"
HP_E_IHQ = "9000124"  # Só existe no CSV da fixture csv_com_hp_e_ihq.
SOLICITACAO_POR_STATUS = {
    "AC": "9000115",
    "EC": "9000116",
    "CO": "9000117",
    "AE": "9000118",
    "PE": "9000119",
    "EX": "9000120",
    "LI": "9000121",
    "CA": "9000122",
}

DADOS_HP = {"quantidade_pecas": 2, "procedimento_id": 5}
ID_ANATOMOPATOLOGICO_GERAL = PROCEDIMENTOS_HP_INICIAIS.index("Anatomopatológico geral") + 1
TEXTO_CLINICO_DO_EXEMPLO = "Texto clínico fictício"
CHECKLIST = {"sigla_confere": True, "descricao_confere": True, "recipientes_confere": True}
# Meio do ano em Recife: os números saem com o sufixo /26.
MOMENTO_FIXO = datetime(2026, 6, 1, 15, 0, tzinfo=timezone.utc)


def exame(tipo: str, **extras: Any) -> Dict[str, Any]:
    """Monta o pedido de recebimento de um exame com o checklist completo (e os dados de HP)."""
    pedido: Dict[str, Any] = {"tipo": tipo, "checklist": CHECKLIST}
    if tipo == "HP":
        pedido.update(DADOS_HP)
    return {**pedido, **extras}


@pytest.fixture(autouse=True)
def csv_de_exemplo(monkeypatch):
    """Garante que os testes nunca usem outro CSV, mesmo com o .env apontando para o real."""
    monkeypatch.setenv("SOLICITACAO_CSV_PATH", str(CSV_EXEMPLO))


@pytest.fixture(autouse=True)
def relogio_fixo(monkeypatch):
    """Fixa o relógio do controller para o ano do nº interno não depender da data do teste."""
    monkeypatch.setattr(recebimento_controller, "_agora", lambda: MOMENTO_FIXO)


@pytest_asyncio.fixture
async def banco(tmp_path):
    """Cria um banco SQLite em arquivo temporário e o usa no lugar de data/app.db."""
    gerenciador = DatabaseManager(f"sqlite+aiosqlite:///{tmp_path / 'teste.db'}")
    async with gerenciador.engine.begin() as conexao:
        await conexao.run_sync(Base.metadata.create_all)

    async def sessao_de_teste():
        """Fornece uma sessão do banco temporário."""
        async for sessao in gerenciador.get_session():
            yield sessao

    app.dependency_overrides[get_app_db_session] = sessao_de_teste
    yield gerenciador
    app.dependency_overrides.pop(get_app_db_session, None)
    await gerenciador.close_connection()


@pytest_asyncio.fixture
async def anonimo(banco):
    """Cliente HTTP sem token."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://teste") as cliente:
        yield cliente


@pytest_asyncio.fixture
async def api(banco):
    """Cliente HTTP autenticado."""
    token = auth_handler.create_access_token({"username": USUARIO, "groups": []})
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://teste",
        headers={"Authorization": f"Bearer {token}"},
    ) as cliente:
        yield cliente


async def consultar(banco: DatabaseManager, consulta: Any) -> List[Any]:
    """Executa uma consulta no banco temporário e retorna os objetos encontrados."""
    async with banco.async_session_maker() as sessao:
        return list((await sessao.execute(consulta)).scalars())


async def motivo_id(api: AsyncClient, descricao: Optional[str] = None) -> int:
    """Retorna o id do motivo com a descrição informada (ou do primeiro da lista)."""
    motivos = (await api.get(f"{BASE}/motivos-nao-conformidade")).json()
    if descricao is None:
        return motivos[0]["id"]
    return next(motivo["id"] for motivo in motivos if motivo["descricao"] == descricao)


async def devolver(api: AsyncClient, codigo: str, **extras: Any) -> Any:
    """Registra uma não conformidade com o primeiro motivo da lista."""
    corpo = {"motivo_id": await motivo_id(api), "detalhamento": "Frasco sem etiqueta.", **extras}
    return await api.post(f"{URL}/{codigo}/nao-conformidades", json=corpo)


async def receber(api: AsyncClient, codigo: str, *exames: Union[str, Dict[str, Any]]) -> Any:
    """Recebe os exames informados; um tipo solto vira um pedido completo (ver `exame`)."""
    corpo = {"exames": [exame(item) if isinstance(item, str) else item for item in exames]}
    return await api.post(f"{URL}/{codigo}/recebimentos", json=corpo)


def numero(sequencial: int, prefixo: str = "HP", ano: int = 26) -> str:
    """Nº interno esperado no formato da planilha, ex.: HP-0001/26."""
    return f"{prefixo}-{sequencial:04d}/{ano:02d}"


def bloco(dados: Dict[str, Any], tipo: str) -> Dict[str, Any]:
    """Bloco de um tipo de exame na tela de conferência."""
    return next(item for item in dados["exames"] if item["tipo"] == tipo)


class ProviderFixo(SolicitacaoProviderInterface):
    """Retorna uma solicitação montada pelo teste, para casos que não existem no CSV real."""

    def __init__(self, itens: List[Dict[str, Any]], origem: str = "Ambulatório") -> None:
        """Guarda as amostras e a origem da solicitação."""
        self.itens = itens
        self.origem = origem

    async def obter_solicitacao_por_codigo(self, codigo: str) -> Optional[Dict[str, Any]]:
        """Retorna a solicitação com as amostras recebidas no construtor."""
        return {
            "codigo": codigo,
            "data_solicitacao": "2026-03-02",
            "nome_paciente": "C.A.R.",
            "data_nascimento": "1980-01-01",
            "prontuario": "99999999",
            "especialidade": "TESTE",
            "convenio": "SUS",
            "origem": self.origem,
            "unidade": "TESTE",
            "informacoes_clinica": None,
            "itens": self.itens,
        }

    async def listar_solicitacoes(self, *_: Any) -> Dict[str, Any]:
        """Os testes com este provider não usam a lista."""
        return {"total": 0, "solicitacoes": []}


def item_fixo(
    codigo_lab: str = "207", cod_status: str = "CO", numero: int = 1, sigla: str = "APECR"
) -> Dict[str, Any]:
    """Monta uma amostra para o ProviderFixo."""
    return {
        "numero_amostra": numero,
        "codigo_lab": codigo_lab,
        "sigla_exame": sigla,
        "nome_exame": "ANATOMOPATOLÓGICO - PEÇA CIRÚRGICA",
        "descricao_material": "Fragmento",
        "cod_status_item": cod_status,
        "status_item_exame": "COLETADO",
    }


@pytest.fixture
def usar_provider_fixo():
    """Troca o provider de solicitações por um ProviderFixo com as amostras informadas."""

    def trocar(*itens: Dict[str, Any], origem: str = "Ambulatório") -> None:
        """Instala o provider com as amostras (e a origem) do teste."""
        app.dependency_overrides[_get_solicitacao_csv_provider] = lambda: ProviderFixo(list(itens), origem)

    yield trocar
    app.dependency_overrides.pop(_get_solicitacao_csv_provider, None)


# --- Parser do código lido ---
@pytest.mark.parametrize(
    "lido,esperado",
    [
        ("9000101", ("9000101", None)),
        ("100123", ("100123", None)),
        (" 9000101 ", ("9000101", None)),
        ("9000101001", ("9000101", 1)),
        ("100123030", ("100123", 30)),
        ("9000101-1", ("9000101", 1)),
        ("9000101-30", ("9000101", 30)),
        ("100123-2", ("100123", 2)),
        ("9000101-001", ("9000101", 1)),
    ],
)
async def test_parser_aceita_os_formatos_da_etiqueta(lido, esperado):
    assert interpretar_codigo_lido(lido) == esperado


@pytest.mark.parametrize(
    "lido",
    [
        "",
        "abc",
        "12345",
        "99000101",  # 8 dígitos: ambíguo e igual ao tamanho do prontuário.
        "90001010011",
        "9000101000",  # Amostra zero.
        "9000101-0",
        "9000101-",
        "9000101-1234",
        "-1",
        "9000101.1",
    ],
)
async def test_parser_recusa_outros_formatos(lido):
    assert interpretar_codigo_lido(lido) is None


@pytest.mark.parametrize("formato", ["{}", "{}001", "{}-1"])
async def test_os_tres_formatos_abrem_a_solicitacao(api, formato):
    resposta = await api.get(f"{URL}/{formato.format(HP_TRES_AMOSTRAS)}")

    assert resposta.status_code == 200
    assert resposta.json()["codigo"] == HP_TRES_AMOSTRAS


async def test_codigo_de_6_digitos_abre_a_solicitacao(api):
    resposta = await api.get(f"{URL}/{CODIGO_6_DIGITOS}001")

    assert resposta.status_code == 200
    assert resposta.json()["codigo"] == CODIGO_6_DIGITOS


async def test_codigo_lido_invalido_retorna_422_com_detalhe(api):
    resposta = await api.get(f"{URL}/99000101")

    assert resposta.status_code == 422
    assert "inválido" in resposta.json()["detail"]



# --- Etiqueta interna (nº interno impresso pelo sistema) ---
@pytest.mark.parametrize(
    "lido,esperado",
    [
        ("HP-0001/26", ("HP-0001/26", None)),
        (" hp-0001/26-2 ", ("HP-0001/26", 2)),
        ("CV-12345/30-10", ("CV-12345/30", 10)),
    ],
)
async def test_etiqueta_interna_e_interpretada(lido, esperado):
    assert interpretar_etiqueta_interna(lido) == esperado


@pytest.mark.parametrize("lido", ["HP 1", "HP-1/26", "HP-0001/2026", "9000101", "HP-0001/26-0", "H-0001/26"])
async def test_etiqueta_interna_recusa_outros_formatos(lido):
    assert interpretar_etiqueta_interna(lido) is None


async def test_codigo_da_etiqueta_interna():
    assert montar_codigo_etiqueta("HP-0001/26") == "HP-0001/26"
    assert montar_codigo_etiqueta("HP-0001/26", 2) == "HP-0001/26-2"


@pytest.mark.parametrize(
    "prefixo,sequencial,ano,esperado",
    [("HP", 1, 2026, "HP-0001/26"), ("CV", 12345, 2030, "CV-12345/30"), ("HD", 7, 2100, "HD-0007/00")],
)
async def test_formato_do_numero_interno(prefixo, sequencial, ano, esperado):
    assert formatar_numero_interno(prefixo, sequencial, ano) == esperado


async def test_busca_pela_etiqueta_interna_abre_a_solicitacao(api):
    await receber(api, HP_TRES_AMOSTRAS, "HP")

    com_amostra = await api.get(f"{BASE}/busca", params={"codigo": "HP-0001/26-2"})
    sem_amostra = await api.get(f"{BASE}/busca", params={"codigo": "hp-0001/26"})
    do_aghu = await api.get(f"{BASE}/busca", params={"codigo": f"{SO_HP}-1"})

    assert com_amostra.status_code == 200
    assert com_amostra.json()["codigo"] == HP_TRES_AMOSTRAS
    assert com_amostra.json()["numero_amostra_lida"] == 2
    assert sem_amostra.json()["numero_amostra_lida"] is None
    assert do_aghu.json()["codigo"] == SO_HP


async def test_busca_por_numero_interno_inexistente_retorna_404(api):
    resposta = await api.get(f"{BASE}/busca", params={"codigo": "HP-0099/26"})

    assert resposta.status_code == 404
    assert "HP-0099/26" in resposta.json()["detail"]


async def test_busca_por_amostra_inexistente_do_exame_retorna_404(api):
    await receber(api, SO_HP, "HP")

    resposta = await api.get(f"{BASE}/busca", params={"codigo": "HP-0001/26-9"})

    assert resposta.status_code == 404


# --- Tipo do exame vem de codigo_lab; só os laboratórios configurados são recebíveis ---
@pytest.mark.parametrize(
    "codigo,tipo,prefixo,sigla",
    [
        (SO_HP, "HP", "HP", "APECR"),
        (CG_LIQUIDO, "CG", "CG", "CITOP"),
        (CCV, "CCV", "CV", "CCVM"),
        (CO, "CO", "CO", "CONGE"),
        (IHQ, "IHQ", "IH", "IMUHI"),
        (CODIGO_6_DIGITOS, "HP", "HD", "HPDER"),
    ],
)
async def test_tipo_vem_do_codigo_lab_e_sigla_so_descreve_o_exame(api, codigo, tipo, prefixo, sigla):
    resposta = await api.get(f"{URL}/{codigo}")

    assert resposta.status_code == 200
    bloco_do_exame = resposta.json()["exames"][0]
    assert (bloco_do_exame["tipo"], bloco_do_exame["prefixo"]) == (tipo, prefixo)
    assert bloco_do_exame["siglas"] == [sigla]
    assert bloco_do_exame["amostras"][0]["sigla_exame"] == sigla
    assert bloco_do_exame["nome_exame"]


async def test_mapeamento_inicial_tem_os_5_tipos(banco):
    linhas = await consultar(banco, select(BancadaLaboratorio))

    assert {(linha.codigo_lab, linha.bancada, linha.prefixo) for linha in linhas} == {
        ("207", "HP", "HP"),
        ("203", "CG", "CG"),
        ("139", "CCV", "CV"),
        ("205", "CO", "CO"),
        ("209", "IHQ", "IH"),
    }
    assert len(BANCADAS_INICIAIS) == 5


async def test_laboratorio_inativo_deixa_de_ser_recebivel(api, banco):
    async with banco.async_session_maker() as sessao:
        await sessao.execute(
            update(BancadaLaboratorio)
            .where(BancadaLaboratorio.codigo_lab == "207")
            .values(ativo=False)
        )
        await sessao.commit()

    resposta = await api.get(f"{URL}/{SO_HP}")

    assert resposta.status_code == 422
    assert "Anatomia Patológica" in resposta.json()["detail"]


async def test_item_de_laboratorio_nao_mapeado_e_ignorado(api, usar_provider_fixo):
    usar_provider_fixo(item_fixo(), item_fixo(codigo_lab="999", numero=2))

    resposta = await api.get(f"{URL}/{SO_HP}")

    numeros = [amostra["numero_amostra"] for item in resposta.json()["exames"] for amostra in item["amostras"]]
    assert numeros == [1]


async def test_tipo_que_nao_esta_na_solicitacao_nao_pode_ser_recebido(api, banco):
    resposta = await receber(api, SO_HP, "CG")

    assert resposta.status_code == 422
    assert "CG" in resposta.json()["detail"]
    assert await consultar(banco, select(Exame)) == []


async def test_solicitacao_so_de_laboratorio_nao_mapeado_retorna_422(api, usar_provider_fixo):
    usar_provider_fixo(item_fixo(codigo_lab="999"))

    resposta = await api.get(f"{URL}/{SO_HP}")

    assert resposta.status_code == 422


async def test_tela_recebe_os_dados_do_paciente_e_da_clinica(api):
    resposta = await api.get(f"{URL}/{SO_HP}")

    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["paciente"]["nome"] == "Z.Y.X."
    assert dados["paciente"]["prontuario"] == "99000101"
    assert dados["paciente"]["data_nascimento"] == "1980-05-14"
    assert isinstance(dados["paciente"]["idade"], int)
    assert dados["data_solicitacao"] == "2026-03-02"
    assert dados["origem"] == "Internação"
    assert dados["especialidade"] == "CIRURGIA GERAL"
    assert dados["unidade"] == "9º SUL"
    assert dados["informacoes_clinica"].startswith(TEXTO_CLINICO_DO_EXEMPLO)


async def test_idade_e_calculada_com_a_data_do_aghu(api, monkeypatch):
    monkeypatch.setattr(
        recebimento_controller, "_agora", lambda: datetime(2026, 5, 14, 15, 0, tzinfo=timezone.utc)
    )

    resposta = await api.get(f"{URL}/{SO_HP}")

    assert resposta.json()["paciente"]["idade"] == 46


# --- Lista inicial paginada (UC001) ---
async def test_lista_vem_paginada_com_co_primeiro_e_depois_da_mais_antiga(api):
    resposta = await api.get(f"{URL}?pagina=1&por_pagina=5")

    assert resposta.status_code == 200
    dados = resposta.json()
    assert (dados["pagina"], dados["por_pagina"]) == (1, 5)
    assert len(dados["solicitacoes"]) == 5
    assert dados["total_paginas"] == -(-dados["total"] // 5)
    # As duas solicitações com CO (04/03 e 05/03) abrem a lista; as demais seguem da mais antiga.
    assert [item["codigo"] for item in dados["solicitacoes"][:2]] == [CO, CO_E_HP]
    todas = (await api.get(f"{URL}?por_pagina=100")).json()["solicitacoes"][2:]
    datas = [item["data_solicitacao"] for item in todas]
    assert datas == sorted(datas)
    assert todas[0]["codigo"] == CODIGO_6_DIGITOS


async def test_paginas_nao_repetem_solicitacoes(api):
    primeira = (await api.get(f"{URL}?pagina=1&por_pagina=4")).json()
    segunda = (await api.get(f"{URL}?pagina=2&por_pagina=4")).json()

    codigos_1 = {item["codigo"] for item in primeira["solicitacoes"]}
    codigos_2 = {item["codigo"] for item in segunda["solicitacoes"]}
    assert len(codigos_2) == 4
    assert not codigos_1 & codigos_2


async def test_pagina_alem_do_fim_vem_vazia(api):
    resposta = await api.get(f"{URL}?pagina=999")

    assert resposta.status_code == 200
    assert resposta.json()["solicitacoes"] == []
    assert resposta.json()["total"] > 0


@pytest.mark.parametrize(
    "consulta", ["pagina=0", "por_pagina=0", "por_pagina=101", "pagina=x", "somente_recebiveis=talvez"]
)
async def test_parametros_invalidos_da_lista_retornam_400(api, consulta):
    resposta = await api.get(f"{URL}?{consulta}")

    assert resposta.status_code == 400
    assert isinstance(resposta.json()["detail"], str)


async def test_filtro_padrao_esconde_solicitacoes_so_com_status_bloqueado(api):
    filtrada = (await api.get(f"{URL}?por_pagina=100")).json()
    completa = (await api.get(f"{URL}?por_pagina=100&somente_recebiveis=false")).json()

    codigos = {item["codigo"] for item in filtrada["solicitacoes"]}
    todos = {item["codigo"] for item in completa["solicitacoes"]}
    bloqueadas = {SOLICITACAO_POR_STATUS[status_item] for status_item in ("EX", "LI", "CA")}
    assert not codigos & bloqueadas
    assert bloqueadas <= todos
    assert STATUS_MISTOS in codigos
    assert completa["total"] == filtrada["total"] + 3


async def test_lista_nao_expoe_informacoes_clinicas(api):
    resposta = await api.get(f"{URL}?por_pagina=100")

    assert TEXTO_CLINICO_DO_EXEMPLO not in resposta.text


async def test_linha_da_lista_resume_a_solicitacao(api):
    dados = (await api.get(f"{URL}?por_pagina=100")).json()
    linha = next(item for item in dados["solicitacoes"] if item["codigo"] == CO_E_HP)

    assert linha["paciente"]["nome"] == "E.D.C."
    assert linha["paciente"]["prontuario"] == "99000108"
    assert isinstance(linha["paciente"]["idade"], int)
    assert linha["bancadas"] == ["CO", "HP"]
    assert (linha["total_amostras"], linha["amostras_recebiveis"]) == (2, 2)
    assert linha["numeros_internos"] == []
    assert linha["motivo_devolucao"] is None
    assert linha["situacao"] == "AGUARDANDO"


async def linha_da_lista(api: AsyncClient, codigo: str, completa: bool = False) -> Optional[Dict[str, Any]]:
    """Retorna a linha da solicitação na lista padrão (ou na completa), ou None se ela não aparecer."""
    consulta = "&somente_recebiveis=false" if completa else ""
    dados = (await api.get(f"{URL}?por_pagina=100{consulta}")).json()
    return next((item for item in dados["solicitacoes"] if item["codigo"] == codigo), None)


async def codigos_da_lista_padrao(api: AsyncClient, por_pagina: int = 100) -> List[str]:
    """Percorre todas as páginas da lista padrão e devolve os códigos, na ordem."""
    codigos: List[str] = []
    pagina = 1
    while True:
        corpo = (await api.get(f"{URL}?pagina={pagina}&por_pagina={por_pagina}")).json()
        codigos += [item["codigo"] for item in corpo["solicitacoes"]]
        if pagina >= corpo["total_paginas"]:
            return codigos
        pagina += 1


async def test_situacao_na_lista_acompanha_o_recebimento(api):
    assert (await linha_da_lista(api, CO_E_HP))["situacao"] == "AGUARDANDO"

    await receber(api, CO_E_HP, "CO")
    parcial = await linha_da_lista(api, CO_E_HP)
    assert parcial["situacao"] == "PARCIAL"
    assert parcial["numeros_internos"] == [numero(1, "CO")]
    assert parcial["amostras_recebiveis"] == 1

    # Com todos os exames recebidos, ela sai da lista padrão; continua na completa e no detalhe.
    await receber(api, CO_E_HP, "HP")
    assert await linha_da_lista(api, CO_E_HP) is None
    recebida = await linha_da_lista(api, CO_E_HP, completa=True)
    assert recebida["situacao"] == "RECEBIDA"
    assert recebida["numeros_internos"] == [numero(1, "CO"), numero(1)]
    assert recebida["amostras_recebiveis"] == 0
    assert (await api.get(f"{URL}/{CO_E_HP}")).json()["situacao"] == "RECEBIDA"


async def test_situacao_devolvida_na_lista_e_bloqueada_so_no_detalhe(api):
    await devolver(api, SO_HP)

    devolvida = await linha_da_lista(api, SO_HP)
    assert devolvida["situacao"] == "DEVOLVIDA"
    assert devolvida["motivo_devolucao"] == MOTIVOS_INICIAIS[0]
    so_li = SOLICITACAO_POR_STATUS["LI"]
    assert await linha_da_lista(api, so_li) is None
    assert (await linha_da_lista(api, so_li, completa=True))["situacao"] == "BLOQUEADA"
    assert (await api.get(f"{URL}/{so_li}")).json()["situacao"] == "BLOQUEADA"


# --- Lista padrão: só solicitações com amostra ainda recebível ---
async def test_solicitacao_so_com_itens_li_nao_aparece_na_lista(api):
    codigos = await codigos_da_lista_padrao(api)

    assert SOLICITACAO_POR_STATUS["LI"] not in codigos
    assert SOLICITACAO_POR_STATUS["CO"] in codigos


async def test_solicitacao_com_todas_as_amostras_recebidas_nao_aparece(api):
    assert SO_HP in await codigos_da_lista_padrao(api)

    await receber(api, SO_HP, "HP")
    await receber(api, TRES_BANCADAS, "CCV", "CG", "HP")

    codigos = await codigos_da_lista_padrao(api)
    assert SO_HP not in codigos
    assert TRES_BANCADAS not in codigos


async def test_situacoes_da_lista_padrao_sao_so_as_tres_da_recepcao(api):
    await receber(api, CO_E_HP, "CO")
    await devolver(api, SO_HP)
    await receber(api, HP_TRES_AMOSTRAS, "HP")

    corpo = (await api.get(f"{URL}?por_pagina=100")).json()

    assert {item["situacao"] for item in corpo["solicitacoes"]} == {"AGUARDANDO", "PARCIAL", "DEVOLVIDA"}


@pytest.fixture
def csv_com_hp_e_ihq(monkeypatch, tmp_path):
    """CSV de exemplo com mais uma solicitação: HP (amostra 1) e IHQ com status CO (amostra 2)."""
    with CSV_EXEMPLO.open(encoding="utf-8", newline="") as arquivo:
        leitor = csv.DictReader(arquivo)
        colunas = leitor.fieldnames
        linhas = list(leitor)
    modelo = next(linha for linha in linhas if linha["codigo_solicitacao"] == SO_HP)
    novas = [
        {**modelo, "codigo_solicitacao": HP_E_IHQ, "numero_amostra": "1"},
        {
            **modelo,
            "codigo_solicitacao": HP_E_IHQ,
            "numero_amostra": "2",
            "codigo_lab": "209",
            "sigla_exame": "IMUHI",
            "nome_exame": "IMUNO-HISTOQUÍMICA",
            "cod_status_item": "CO",
            "status_item_exame": "COLETADO",
        },
    ]
    caminho = tmp_path / "solicitacoes_com_hp_e_ihq.csv"
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=colunas)
        escritor.writeheader()
        escritor.writerows(linhas + novas)
    monkeypatch.setenv("SOLICITACAO_CSV_PATH", str(caminho))


async def test_hp_recebido_e_ihq_ainda_recebivel_aparece_como_parcial(api, csv_com_hp_e_ihq):
    resposta = await receber(api, HP_E_IHQ, "HP")
    assert resposta.status_code == 201

    linha = await linha_da_lista(api, HP_E_IHQ)

    assert linha is not None
    assert linha["situacao"] == "PARCIAL"
    assert linha["numeros_internos"] == [numero(1)]
    assert linha["amostras_recebiveis"] == 1


async def test_total_e_paginacao_consideram_so_as_que_aparecem(api):
    antes = (await api.get(f"{URL}?por_pagina=3")).json()["total"]

    await receber(api, SO_HP, "HP")
    await receber(api, CO, "CO")
    await receber(api, CO_E_HP, "CO")  # Fica: o HP ainda é recebível.

    corpo = (await api.get(f"{URL}?por_pagina=3")).json()
    codigos = await codigos_da_lista_padrao(api, por_pagina=3)
    assert corpo["total"] == antes - 2
    assert corpo["total_paginas"] == -(-corpo["total"] // 3)
    assert len(codigos) == len(set(codigos)) == corpo["total"]
    assert SO_HP not in codigos and CO not in codigos
    assert CO_E_HP in codigos
    vazia = (await api.get(f"{URL}?pagina={corpo['total_paginas'] + 1}&por_pagina=3")).json()
    assert vazia["solicitacoes"] == []


async def test_laboratorio_inativo_sai_da_lista(api, banco):
    async with banco.async_session_maker() as sessao:
        await sessao.execute(
            update(BancadaLaboratorio)
            .where(BancadaLaboratorio.codigo_lab == "209")
            .values(ativo=False)
        )
        await sessao.commit()

    dados = (await api.get(f"{URL}?por_pagina=100&somente_recebiveis=false")).json()

    assert IHQ not in {item["codigo"] for item in dados["solicitacoes"]}


# --- Conferência (UC002) ---
async def test_detalhe_traz_situacao_e_urgencia(api):
    aguardando = (await api.get(f"{URL}/{SO_HP}")).json()
    assert aguardando["situacao"] == "AGUARDANDO"
    assert aguardando["urgente"] is False

    com_co = (await api.get(f"{URL}/{CO_E_HP}")).json()
    assert com_co["urgente"] is True

    await receber(api, CO_E_HP, "CO")
    parcial = (await api.get(f"{URL}/{CO_E_HP}")).json()
    assert parcial["situacao"] == "PARCIAL"

    await receber(api, SO_HP, exame("HP", urgente=True))
    recebida = (await api.get(f"{URL}/{SO_HP}")).json()
    assert recebida["situacao"] == "RECEBIDA"
    assert recebida["urgente"] is True

    bloqueada = (await api.get(f"{URL}/{SOLICITACAO_POR_STATUS['LI']}")).json()
    assert bloqueada["situacao"] == "BLOQUEADA"


async def test_detalhe_mostra_o_que_foi_gravado_no_recebimento(api):
    await receber(api, HP_TRES_AMOSTRAS, exame("HP", quantidade_pecas=3, urgente=True, procedimento_id=2))

    hp = bloco((await api.get(f"{URL}/{HP_TRES_AMOSTRAS}")).json(), "HP")

    assert hp["recebivel"] is False
    gravado = hp["recebido"]
    assert gravado["numero_interno"] == numero(1)
    assert gravado["quantidade_pecas"] == 3
    assert gravado["urgente"] is True
    assert gravado["procedimento"] == PROCEDIMENTOS_HP_INICIAIS[1]
    assert [amostra["numero_amostra"] for amostra in gravado["amostras"]] == [1, 2, 3]
    assert all(amostra["conferencia"]["conferido_por"] == USUARIO for amostra in gravado["amostras"])
    assert gravado["amostras"][0]["conferencia"]["conferido_em"].endswith("Z")


async def test_detalhe_mostra_material_informado_e_referencia_ao_hp(api):
    await receber(
        api, CITO_SEM_DESCRICAO, exame("HP", descricoes=[{"numero_amostra": 1, "descricao": "Lâmina fictícia"}])
    )
    await receber(api, IHQ, exame("IHQ", referencia_hp="HP-2025/24"))

    cito = bloco((await api.get(f"{URL}/{CITO_SEM_DESCRICAO}")).json(), "HP")
    assert cito["amostras"][0]["material_informado"] == "Lâmina fictícia"
    assert cito["recebido"]["amostras"][0]["descricao_informada"] == "Lâmina fictícia"
    ihq = bloco((await api.get(f"{URL}/{IHQ}")).json(), "IHQ")
    assert ihq["recebido"]["referencia_hp"] == "HP-2025/24"


async def test_detalhe_mostra_a_nao_conformidade_e_a_resolucao(api):
    await devolver(api, SO_HP, numero_cmce="12345", medico_solicitante="Médico Fictício")

    devolvida = (await api.get(f"{URL}/{SO_HP}")).json()
    assert devolvida["situacao"] == "DEVOLVIDA"
    registro = devolvida["nao_conformidades"][0]
    assert registro["motivo"] == MOTIVOS_INICIAIS[0]
    assert registro["detalhamento"] == "Frasco sem etiqueta."
    assert registro["tipo_exame"] == "HP"
    assert (registro["momento"], registro["acao"]) == ("ANTES_RECEBIMENTO", "DEVOLUCAO")
    assert registro["situacao"] == "AGUARDANDO_NOVA_AMOSTRA"
    assert registro["numero_cmce"] == "12345"
    assert registro["medico_solicitante"] == "Médico Fictício"
    assert registro["registrado_por"] == USUARIO
    assert registro["registrado_em"].endswith("Z")
    assert registro["resolvida_em"] is None

    await receber(api, SO_HP, "HP")

    recebida = (await api.get(f"{URL}/{SO_HP}")).json()
    registro = recebida["nao_conformidades"][0]
    assert recebida["situacao"] == "RECEBIDA"
    assert registro["situacao"] == "RECEBIDA_DEPOIS"
    assert registro["resolvida_por"] == USUARIO
    assert registro["resolvida_em"].endswith("Z")


async def test_detalhe_traz_todas_as_colunas_do_aghu(api):
    dados = (await api.get(f"{URL}/{SO_HP}")).json()

    assert dados["convenio"] == "SUS"
    assert dados["exames"][0]["codigo_lab"] == "207"
    assert dados["exames"][0]["amostras"][0]["cod_status_item"] == "CO"


async def test_procedimento_sugerido_vem_da_sigla(api):
    so_hp = bloco((await api.get(f"{URL}/{SO_HP}")).json(), "HP")
    duas_siglas = bloco((await api.get(f"{URL}/{DUAS_SIGLAS_NO_HP}")).json(), "HP")
    cito = bloco((await api.get(f"{URL}/{CITO_SEM_DESCRICAO}")).json(), "HP")

    assert so_hp["procedimento_sugerido_id"] == ID_ANATOMOPATOLOGICO_GERAL
    assert duas_siglas["siglas"] == ["APECR", "MBIOP"]
    assert duas_siglas["procedimento_sugerido_id"] is None
    assert cito["procedimento_sugerido_id"] is None


# --- Código inexistente ---
async def test_codigo_inexistente_retorna_404_com_detalhe(api):
    resposta = await api.get(f"{URL}/9999999")

    assert resposta.status_code == 404
    assert "9999999" in resposta.json()["detail"]


async def test_etiqueta_com_amostra_destaca_a_amostra_lida(api):
    resposta = await api.get(f"{URL}/{HP_TRES_AMOSTRAS}002")

    assert resposta.status_code == 200
    assert resposta.json()["codigo"] == HP_TRES_AMOSTRAS
    assert resposta.json()["numero_amostra_lida"] == 2


async def test_etiqueta_com_amostra_desconhecida_retorna_404(api):
    resposta = await api.get(f"{URL}/{HP_TRES_AMOSTRAS}-9")

    assert resposta.status_code == 404


async def test_numeracao_com_lacunas_e_aceita(api, banco):
    consulta = await api.get(f"{URL}/{COM_LACUNAS}")
    assert [item["numero_amostra"] for item in consulta.json()["exames"][0]["amostras"]] == [3, 5]

    resposta = await receber(api, COM_LACUNAS, "HP")

    assert resposta.status_code == 201
    amostras = await consultar(banco, select(Amostra).order_by(Amostra.numero_amostra))
    assert [item.numero_amostra for item in amostras] == [3, 5]


# --- Status do item no AGHU ---
@pytest.mark.parametrize("status_item", ["AC", "EC", "CO", "AE", "PE"])
async def test_status_que_permitem_recebimento(api, status_item):
    codigo = SOLICITACAO_POR_STATUS[status_item]

    consulta = (await api.get(f"{URL}/{codigo}")).json()["exames"][0]
    assert consulta["recebivel"] is True
    assert consulta["amostras"][0]["cod_status_item"] == status_item

    resposta = await receber(api, codigo, "HP")
    assert resposta.status_code == 201


@pytest.mark.parametrize(
    "status_item,nome", [("EX", "EXECUTANDO"), ("LI", "LIBERADO"), ("CA", "CANCELADO")]
)
async def test_status_que_bloqueiam_recebimento(api, banco, status_item, nome):
    codigo = SOLICITACAO_POR_STATUS[status_item]

    consulta = (await api.get(f"{URL}/{codigo}")).json()["exames"][0]
    assert consulta["recebivel"] is False
    assert nome in consulta["motivo_bloqueio"]
    assert consulta["amostras"][0]["status_item_exame"] == nome

    resposta = await receber(api, codigo, "HP")
    assert resposta.status_code == 422
    assert nome in resposta.json()["detail"]
    assert await consultar(banco, select(SequenciaNumeroInterno)) == []


@pytest.mark.parametrize("status_item", ["EX", "LI", "CA"])
async def test_nao_conformidade_vale_para_status_bloqueado(api, status_item):
    resposta = await devolver(api, SOLICITACAO_POR_STATUS[status_item])

    assert resposta.status_code == 201
    assert resposta.json()["tipos"] == ["HP"]


async def test_status_desconhecido_bloqueia_o_recebimento(api, usar_provider_fixo):
    usar_provider_fixo(item_fixo(cod_status="ZZ"))

    consulta = (await api.get(f"{URL}/{SO_HP}")).json()["exames"][0]
    assert consulta["recebivel"] is False
    assert "ZZ" in consulta["motivo_bloqueio"]

    resposta = await receber(api, SO_HP, "HP")
    assert resposta.status_code == 422


async def test_regra_de_status_vem_do_banco(api, banco):
    async with banco.async_session_maker() as sessao:
        await sessao.execute(
            update(StatusItemAghu)
            .where(StatusItemAghu.codigo == "EX")
            .values(permite_recebimento=True)
        )
        await sessao.commit()

    resposta = await receber(api, SOLICITACAO_POR_STATUS["EX"], "HP")

    assert resposta.status_code == 201


async def test_amostra_bloqueada_bloqueia_o_exame_inteiro(api, banco):
    consulta = (await api.get(f"{URL}/{STATUS_MISTOS}")).json()["exames"][0]
    por_numero = {item["numero_amostra"]: item for item in consulta["amostras"]}
    assert por_numero[1]["motivo_bloqueio"] is not None
    assert por_numero[2]["motivo_bloqueio"] is None
    assert consulta["recebivel"] is False
    assert "Amostra 1" in consulta["motivo_bloqueio"]

    resposta = await receber(api, STATUS_MISTOS, "HP")

    assert resposta.status_code == 422
    assert "não conformidade" in resposta.json()["detail"]
    assert await consultar(banco, select(Exame)) == []


# --- Checklist obrigatório, um por exame (RF004) ---
@pytest.mark.parametrize("item", ["sigla_confere", "descricao_confere", "recipientes_confere"])
async def test_checklist_incompleto_bloqueia_recebimento(api, banco, item):
    resposta = await receber(api, SO_HP, exame("HP", checklist={**CHECKLIST, item: False}))

    assert resposta.status_code == 422
    assert "checklist" in resposta.json()["detail"]
    assert await consultar(banco, select(Exame)) == []
    assert await consultar(banco, select(SequenciaNumeroInterno)) == []


async def test_recebimento_sem_checklist_e_bloqueado(api, banco):
    resposta = await receber(api, SO_HP, exame("HP", checklist=None))

    assert resposta.status_code == 422
    assert "checklist" in resposta.json()["detail"]
    assert await consultar(banco, select(Exame)) == []


@pytest.mark.parametrize("valor", ["sim", 1, None])
async def test_checklist_so_aceita_verdadeiro_ou_falso(api, banco, valor):
    resposta = await receber(api, SO_HP, exame("HP", checklist={**CHECKLIST, "sigla_confere": valor}))

    assert resposta.status_code == 400
    assert await consultar(banco, select(Exame)) == []


async def test_checklist_do_exame_vale_para_todas_as_suas_amostras(api, banco):
    resposta = await receber(api, HP_TRES_AMOSTRAS, "HP")

    assert resposta.status_code == 201
    conferencias = await consultar(banco, select(ConferenciaAmostra))
    assert len(conferencias) == 3
    assert all(
        item.sigla_confere and item.descricao_confere and item.recipientes_confere
        for item in conferencias
    )
    assert {item.conferido_por for item in conferencias} == {USUARIO}


async def test_cada_exame_tem_o_proprio_checklist(api, banco):
    sem_checklist_no_hp = await receber(api, CO_E_HP, "CO", exame("HP", checklist=None))
    assert sem_checklist_no_hp.status_code == 422
    assert "HP" in sem_checklist_no_hp.json()["detail"]
    assert await consultar(banco, select(Exame)) == []

    resposta = await receber(api, CO_E_HP, "CO", "HP")
    assert resposta.status_code == 201
    assert len(await consultar(banco, select(ConferenciaAmostra))) == 2


async def test_checklist_completo_conclui_recebimento(api, banco):
    resposta = await receber(api, SO_HP, "HP")

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["codigo"] == SO_HP
    recebido = corpo["exames"][0]
    assert recebido["numero_interno"] == numero(1)
    assert recebido["etapa_atual"] == "RECEPCAO"
    assert recebido["recebido_por"] == USUARIO
    assert recebido["recebido_em"].endswith("Z")
    conferencias = await consultar(banco, select(ConferenciaAmostra))
    assert len(conferencias) == 1
    assert conferencias[0].conferido_por == USUARIO
    assert conferencias[0].conferido_em is not None


@pytest.mark.parametrize(
    "corpo",
    [
        {"exames": []},
        {"amostras": [{"numero_amostra": 1, "receber": True}]},
        {"exames": [{"tipo": "XX", "checklist": CHECKLIST}]},
        {"exames": [{"checklist": CHECKLIST}]},
    ],
)
async def test_corpo_invalido_retorna_400_com_detalhe_em_texto(api, corpo):
    resposta = await api.post(f"{URL}/{SO_HP}/recebimentos", json=corpo)

    assert resposta.status_code == 400
    assert isinstance(resposta.json()["detail"], str)


async def test_mesmo_exame_duas_vezes_no_pedido_retorna_422(api, banco):
    resposta = await receber(api, SO_HP, "HP", "HP")

    assert resposta.status_code == 422
    assert await consultar(banco, select(Exame)) == []


# --- O exame é recebido inteiro, sem recebimento parcial de amostras ---
async def test_exame_e_recebido_com_todas_as_amostras(api, banco):
    resposta = await receber(api, HP_TRES_AMOSTRAS, "HP")

    assert resposta.status_code == 201
    assert [item["numero_amostra"] for item in resposta.json()["exames"][0]["amostras"]] == [1, 2, 3]
    assert len(await consultar(banco, select(Exame))) == 1
    assert len(await consultar(banco, select(Amostra))) == 3


async def test_erro_em_um_exame_nao_grava_nenhum_do_pedido(api, banco):
    resposta = await receber(api, TRES_BANCADAS, "CCV", "CG", exame("HP", quantidade_pecas=None))

    assert resposta.status_code == 422
    assert await consultar(banco, select(Exame)) == []
    assert await consultar(banco, select(SequenciaNumeroInterno)) == []
    assert await consultar(banco, select(AuditLog)) == []


async def test_nome_e_informacoes_clinicas_nao_sao_gravados_no_banco_local(api, banco, tmp_path):
    await receber(api, SO_HP, "HP")
    await devolver(api, HP_TRES_AMOSTRAS)

    exame_gravado = (await consultar(banco, select(Exame)))[0]
    assert exame_gravado.prontuario == "99000101"
    assert not hasattr(exame_gravado, "nome_paciente")
    conteudo = (tmp_path / "teste.db").read_bytes()
    assert b"99000101" in conteudo  # Confirma que a busca abaixo olha os dados gravados.
    assert "Z.Y.X.".encode() not in conteudo
    assert "W.V.U.".encode() not in conteudo
    assert TEXTO_CLINICO_DO_EXEMPLO.encode() not in conteudo


# --- Descrição vazia no AGHU (sigla CITO) ---
async def test_cito_sem_descricao_exige_material_informado(api, banco):
    consulta = (await api.get(f"{URL}/{CITO_SEM_DESCRICAO}")).json()["exames"][0]
    item = consulta["amostras"][0]
    assert item["sigla_exame"] == "CITO"
    assert item["descricao_material"] is None
    assert item["exige_descricao"] is True
    assert consulta["recebivel"] is True

    sem_material = await receber(api, CITO_SEM_DESCRICAO, "HP")
    assert sem_material.status_code == 422
    assert "Informe o material" in sem_material.json()["detail"]

    so_espacos = await receber(
        api, CITO_SEM_DESCRICAO, exame("HP", descricoes=[{"numero_amostra": 1, "descricao": "   "}])
    )
    assert so_espacos.status_code == 422
    assert await consultar(banco, select(SequenciaNumeroInterno)) == []


async def test_cito_com_material_informado_e_recebido(api, banco):
    resposta = await receber(
        api, CITO_SEM_DESCRICAO, exame("HP", descricoes=[{"numero_amostra": 1, "descricao": " Lâmina fictícia "}])
    )

    assert resposta.status_code == 201
    gravada = (await consultar(banco, select(Amostra)))[0]
    assert gravada.descricao_material is None
    assert gravada.descricao_informada == "Lâmina fictícia"


async def test_material_informado_nao_substitui_a_descricao_do_aghu(api, banco):
    resposta = await receber(
        api, SO_HP, exame("HP", descricoes=[{"numero_amostra": 1, "descricao": "Outro texto"}])
    )

    assert resposta.status_code == 201
    gravada = (await consultar(banco, select(Amostra)))[0]
    assert gravada.descricao_material == "Fragmento fictício de cólon"
    assert gravada.descricao_informada is None


async def test_material_de_amostra_de_outro_exame_retorna_422(api, banco):
    resposta = await receber(api, SO_HP, exame("HP", descricoes=[{"numero_amostra": 9, "descricao": "X"}]))

    assert resposta.status_code == 422
    assert await consultar(banco, select(Exame)) == []


async def test_nao_conformidade_de_amostra_sem_descricao_e_aceita(api):
    resposta = await devolver(api, CITO_SEM_DESCRICAO)

    assert resposta.status_code == 201


# --- Paciente Externo ---
async def test_paciente_externo_sem_prontuario_e_recebido(api, banco):
    dados = (await api.get(f"{URL}/{EXTERNO_SEM_PRONTUARIO}")).json()
    assert dados["paciente"]["prontuario"] is None
    assert dados["especialidade"] is None
    assert dados["exames"][0]["recebivel"] is True

    resposta = await receber(api, EXTERNO_SEM_PRONTUARIO, "HP")

    assert resposta.status_code == 201
    gravado = (await consultar(banco, select(Exame)))[0]
    assert gravado.prontuario is None
    assert gravado.especialidade is None
    assert gravado.origem == "Paciente Externo"


async def test_paciente_externo_com_prontuario_guarda_o_prontuario(api, banco):
    resposta = await receber(api, EXTERNO_COM_PRONTUARIO, "CG")

    assert resposta.status_code == 201
    gravado = (await consultar(banco, select(Exame)))[0]
    assert gravado.prontuario == "99000112"
    assert gravado.especialidade is None


# --- Exame externo: como o material chegou (RF006, RF022) ---
ITEM_IHQ_EXTERNO = {"codigo_lab": "209", "sigla": "IMUHI"}


async def test_externo_de_revisao_comeca_na_microscopia(api, banco):
    pedido = exame(
        "HP",
        caminho_externo="REVISAO",
        etapas_realizadas_fora=["MACROSCOPIA", "PROCESSAMENTO"],
        referencia_externa="Hospital X, bloco B-123",
        numero_cmce="CMCE-4567",
    )

    resposta = await receber(api, EXTERNO_SEM_PRONTUARIO, pedido)

    assert resposta.status_code == 201, resposta.text
    recebido = resposta.json()["exames"][0]
    assert recebido["etapa_atual"] == "MICROSCOPIA"
    assert recebido["caminho_externo"] == "REVISAO"
    gravado = (await consultar(banco, select(Exame)))[0]
    assert gravado.externo is True
    assert gravado.caminho_externo == "REVISAO"
    assert gravado.etapa_inicial == "MICROSCOPIA"
    assert gravado.etapa_atual == "MICROSCOPIA"
    assert gravado.etapas_realizadas_fora == ["MACROSCOPIA", "PROCESSAMENTO"]
    assert gravado.referencia_externa == "Hospital X, bloco B-123"
    assert gravado.numero_cmce == "CMCE-4567"
    auditoria = (await consultar(banco, select(AuditLog).where(AuditLog.acao == "RECEBER_EXAME")))[0]
    assert '"caminho_externo": "REVISAO"' in auditoria.dados_novos


async def test_externo_de_ihq_comeca_no_laboratorio_de_ihq(api, banco, usar_provider_fixo):
    usar_provider_fixo(item_fixo(**ITEM_IHQ_EXTERNO), origem="Paciente Externo")

    resposta = await receber(
        api, "9100001", exame("IHQ", caminho_externo="IHQ_EXTERNA", referencia_externa="Lab Y, lâmina 9")
    )

    assert resposta.status_code == 201, resposta.text
    gravado = (await consultar(banco, select(Exame)))[0]
    assert gravado.tipo == "IHQ"
    assert gravado.externo is True
    assert gravado.etapa_inicial == "IHQ"
    assert gravado.etapa_atual == "IHQ"
    assert gravado.exame_origem_id is None
    assert gravado.referencia_externa == "Lab Y, lâmina 9"


async def test_externo_pelo_frasco_segue_o_fluxo_normal(api, banco):
    resposta = await receber(api, EXTERNO_SEM_PRONTUARIO, exame("HP", caminho_externo="FRASCO"))

    assert resposta.status_code == 201, resposta.text
    gravado = (await consultar(banco, select(Exame)))[0]
    assert gravado.externo is True
    assert gravado.caminho_externo == "FRASCO"
    assert gravado.etapa_inicial is None
    assert gravado.etapa_atual == "RECEPCAO"
    assert gravado.etapas_realizadas_fora == []


async def test_externo_sem_caminho_vale_o_frasco(api, banco):
    resposta = await receber(api, EXTERNO_SEM_PRONTUARIO, "HP")

    assert resposta.status_code == 201
    gravado = (await consultar(banco, select(Exame)))[0]
    assert gravado.externo is True
    assert gravado.caminho_externo == "FRASCO"
    assert gravado.etapa_atual == "RECEPCAO"


async def test_exame_interno_nao_e_externo(api, banco):
    resposta = await receber(api, SO_HP, "HP")

    assert resposta.status_code == 201
    gravado = (await consultar(banco, select(Exame)))[0]
    assert gravado.externo is False
    assert gravado.caminho_externo is None
    assert gravado.etapa_inicial is None


@pytest.mark.parametrize(
    "extras",
    [
        {"caminho_externo": "FRASCO"},
        {"caminho_externo": "REVISAO"},
        {"etapas_realizadas_fora": ["MACROSCOPIA"]},
        {"referencia_externa": "Hospital X"},
        {"numero_cmce": "123"},
    ],
)
async def test_dados_de_externo_em_origem_interna_sao_recusados(api, banco, extras):
    resposta = await receber(api, SO_HP, exame("HP", **extras))

    assert resposta.status_code == 422
    assert "Paciente Externo" in resposta.json()["detail"]
    assert await consultar(banco, select(Exame)) == []


async def test_revisao_em_exame_de_ihq_e_recusada(api, banco, usar_provider_fixo):
    usar_provider_fixo(item_fixo(**ITEM_IHQ_EXTERNO), origem="Paciente Externo")

    resposta = await receber(api, "9100001", exame("IHQ", caminho_externo="REVISAO"))

    assert resposta.status_code == 422
    assert "só vale para exame HP" in resposta.json()["detail"]
    assert await consultar(banco, select(Exame)) == []


async def test_ihq_externa_em_exame_de_hp_e_recusada(api, banco):
    resposta = await receber(api, EXTERNO_SEM_PRONTUARIO, exame("HP", caminho_externo="IHQ_EXTERNA"))

    assert resposta.status_code == 422
    assert "só vale para exame IHQ" in resposta.json()["detail"]


async def test_caminho_externo_desconhecido_e_recusado(api):
    resposta = await receber(api, EXTERNO_SEM_PRONTUARIO, exame("HP", caminho_externo="CORREIO"))

    assert resposta.status_code in (400, 422)


async def test_sem_prontuario_fora_de_paciente_externo_bloqueia(api):
    consulta = (await api.get(f"{URL}/{SEM_PRONTUARIO_FORA_DE_EXTERNO}")).json()["exames"][0]
    assert consulta["recebivel"] is False
    assert "Prontuário" in consulta["motivo_bloqueio"]

    resposta = await receber(api, SEM_PRONTUARIO_FORA_DE_EXTERNO, "HP")
    assert resposta.status_code == 422


async def test_exame_guarda_clinica_e_unidade_do_aghu(api, banco):
    await receber(api, SO_HP, "HP")

    gravado = (await consultar(banco, select(Exame)))[0]
    assert gravado.especialidade == "CIRURGIA GERAL"
    assert gravado.unidade == "9º SUL"


# --- Dados que a recepção acrescenta (UC003) ---
async def test_hp_exige_quantidade_de_pecas_e_procedimento(api, banco):
    resposta = await receber(api, SO_HP, {"tipo": "HP", "checklist": CHECKLIST})

    assert resposta.status_code == 422
    assert "peças" in resposta.json()["detail"]
    assert await consultar(banco, select(SequenciaNumeroInterno)) == []


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("quantidade_pecas", 0),
        ("quantidade_pecas", "2"),
        ("urgente", "SIM"),
        ("urgente", "N"),
        ("urgente", None),
        ("procedimento_id", "5"),
    ],
)
async def test_dados_de_hp_so_aceitam_valores_controlados(api, banco, campo, valor):
    resposta = await receber(api, SO_HP, exame("HP", **{campo: valor}))

    assert resposta.status_code == 400
    assert await consultar(banco, select(Exame)) == []


async def test_procedimento_inexistente_retorna_422(api, banco):
    resposta = await receber(api, SO_HP, exame("HP", procedimento_id=999))

    assert resposta.status_code == 422
    assert await consultar(banco, select(SequenciaNumeroInterno)) == []


async def test_hp_grava_dados_complementares(api, banco):
    resposta = await receber(api, SO_HP, exame("HP", quantidade_pecas=3, urgente=True, procedimento_id=2))

    assert resposta.status_code == 201
    assert resposta.json()["exames"][0]["urgente"] is True
    gravado = (await consultar(banco, select(Exame)))[0]
    assert (gravado.quantidade_pecas, gravado.urgente, gravado.procedimento_id) == (3, True, 2)


async def test_urgencia_padrao_e_nao(api, banco):
    await receber(api, SO_HP, "HP")

    assert (await consultar(banco, select(Exame)))[0].urgente is False


async def test_procedimentos_vem_do_banco(api):
    resposta = await api.get(f"{BASE}/procedimentos-hp")

    assert [item["descricao"] for item in resposta.json()] == PROCEDIMENTOS_HP_INICIAIS


async def test_outro_tipo_nao_exige_dados_de_hp(api, banco):
    resposta = await receber(api, CG_LIQUIDO, {"tipo": "CG", "checklist": CHECKLIST})

    assert resposta.status_code == 201
    gravado = (await consultar(banco, select(Exame)))[0]
    assert gravado.quantidade_pecas is None
    assert gravado.procedimento_id is None
    assert gravado.urgente is False


async def test_co_entra_urgente_mesmo_sem_marcar(api, banco):
    resposta = await receber(api, CO, exame("CO", urgente=False))

    assert resposta.status_code == 201
    assert resposta.json()["exames"][0]["urgente"] is True
    assert (await consultar(banco, select(Exame)))[0].urgente is True


async def test_ihq_guarda_referencia_ao_hp(api, banco):
    resposta = await receber(api, IHQ, exame("IHQ", referencia_hp=" HP-2025/24 "))

    assert resposta.status_code == 201
    assert (await consultar(banco, select(Exame)))[0].referencia_hp == "HP-2025/24"


async def test_ihq_sem_referencia_e_aceita(api, banco):
    resposta = await receber(api, IHQ, "IHQ")

    assert resposta.status_code == 201
    assert (await consultar(banco, select(Exame)))[0].referencia_hp is None


@pytest.mark.parametrize("referencia", ["HP 24", "HP-25/24", "HP-2025/0", "CG-2025/24", "HP-2025/"])
async def test_ihq_com_referencia_invalida_retorna_422(api, banco, referencia):
    resposta = await receber(api, IHQ, exame("IHQ", referencia_hp=referencia))

    assert resposta.status_code == 422
    assert "HP-AAAA/N" in resposta.json()["detail"]
    assert await consultar(banco, select(SequenciaNumeroInterno)) == []


# --- Vários exames na mesma solicitação (UC006) ---
async def exames_por_tipo(banco: DatabaseManager) -> Dict[str, Any]:
    """Exames gravados, indexados pelo tipo."""
    return {item.tipo: item for item in await consultar(banco, select(Exame))}


async def test_ihq_recebida_com_o_hp_dispensa_checklist_e_fica_vinculada(api, banco, usar_provider_fixo):
    usar_provider_fixo(item_fixo(), item_fixo(codigo_lab="209", numero=2, sigla="IMUHI"))

    resposta = await receber(api, SO_HP, "HP", {"tipo": "IHQ"})

    assert resposta.status_code == 201
    assert sorted(item["numero_interno"] for item in resposta.json()["exames"]) == [
        numero(1),
        numero(1, "IH"),
    ]
    gravados = await exames_por_tipo(banco)
    assert gravados["IHQ"].exame_origem_id == gravados["HP"].id
    assert len(await consultar(banco, select(ConferenciaAmostra))) == 1


async def test_ihq_recebida_depois_se_vincula_ao_hp_ja_recebido(api, banco, usar_provider_fixo):
    usar_provider_fixo(item_fixo(), item_fixo(codigo_lab="209", numero=2, sigla="IMUHI"))
    await receber(api, SO_HP, "HP")

    sem_checklist = await receber(api, SO_HP, {"tipo": "IHQ"})
    assert sem_checklist.status_code == 422

    resposta = await receber(api, SO_HP, "IHQ")

    assert resposta.status_code == 201
    gravados = await exames_por_tipo(banco)
    assert gravados["IHQ"].exame_origem_id == gravados["HP"].id


async def test_hp_da_sobra_da_congelacao_e_um_hp_comum_sem_vinculo(api, banco):
    """A sobra volta à Recepção e é recebida como HP comum, com número próprio (RF024, P14)."""
    resposta = await receber(api, CO_E_HP, "HP", "CO")

    assert resposta.status_code == 201
    assert [item["numero_interno"] for item in resposta.json()["exames"]] == [numero(1, "CO"), numero(1)]
    gravados = await exames_por_tipo(banco)
    assert gravados["HP"].exame_origem_id is None
    assert gravados["CO"].exame_origem_id is None
    assert gravados["HP"].etapa_atual == "RECEPCAO"


async def test_hp_da_sobra_recebido_depois_tambem_nao_se_vincula(api, banco):
    await receber(api, CO_E_HP, "CO")

    resposta = await receber(api, CO_E_HP, "HP")

    assert resposta.status_code == 201
    gravados = await exames_por_tipo(banco)
    assert gravados["HP"].exame_origem_id is None


@pytest.mark.parametrize("codigo_lab,tipo", [("203", "CG"), ("139", "CCV")])
async def test_ihq_nao_se_vincula_a_citologia(api, banco, usar_provider_fixo, codigo_lab, tipo):
    usar_provider_fixo(
        item_fixo(codigo_lab=codigo_lab, sigla="CITOP"),
        item_fixo(codigo_lab="209", numero=2, sigla="IMUHI"),
    )

    # Sem HP na solicitação, a IHQ não usa o material da citologia: precisa do próprio checklist.
    sem_checklist = await receber(api, SO_HP, tipo, {"tipo": "IHQ"})
    assert sem_checklist.status_code == 422
    assert "IHQ" in sem_checklist.json()["detail"]

    resposta = await receber(api, SO_HP, tipo, "IHQ")

    assert resposta.status_code == 201
    gravados = await exames_por_tipo(banco)
    assert gravados["IHQ"].exame_origem_id is None
    assert len(await consultar(banco, select(ConferenciaAmostra))) == 2


async def test_exame_sem_origem_na_solicitacao_fica_sem_vinculo(api, banco):
    await receber(api, IHQ, "IHQ")

    assert (await consultar(banco, select(Exame)))[0].exame_origem_id is None


# --- Não conformidade antes do recebimento (UC004) ---
async def test_nao_conformidade_devolve_sem_consumir_numero(api, banco):
    motivo = await motivo_id(api)

    resposta = await devolver(api, SO_HP)

    assert resposta.status_code == 201
    dados = resposta.json()
    assert dados["motivo"] == MOTIVOS_INICIAIS[0]
    assert dados["tipos"] == ["HP"]
    assert dados["codigo"] == SO_HP

    registro = (await consultar(banco, select(NaoConformidade)))[0]
    assert registro.id == dados["id"]
    assert registro.motivo_id == motivo
    assert registro.codigo_solicitacao == SO_HP
    assert registro.tipo_exame == "HP"
    assert registro.exame_id is None
    assert (registro.momento, registro.acao) == ("ANTES_RECEBIMENTO", "DEVOLUCAO")
    assert registro.situacao == "AGUARDANDO_NOVA_AMOSTRA"
    assert registro.detalhamento == "Frasco sem etiqueta."
    assert registro.registrado_por == USUARIO
    assert registro.registrado_em is not None
    assert await consultar(banco, select(Exame)) == []
    assert await consultar(banco, select(SequenciaNumeroInterno)) == []

    # A devolução não pode afetar o número do próximo recebimento.
    assert (await receber(api, CO, "CO")).json()["exames"][0]["numero_interno"] == numero(1, "CO")
    assert (await receber(api, HP_TRES_AMOSTRAS, "HP")).json()["exames"][0]["numero_interno"] == numero(1)


async def test_nao_conformidade_gera_um_registro_por_exame_pendente(api, banco):
    await receber(api, CO_E_HP, "CO")

    resposta = await devolver(api, CO_E_HP)

    assert resposta.status_code == 201
    assert resposta.json()["tipos"] == ["HP"]
    assert [registro.tipo_exame for registro in await consultar(banco, select(NaoConformidade))] == ["HP"]


async def test_nao_conformidade_guarda_cmce_e_medico(api, banco):
    resposta = await devolver(api, SO_HP, numero_cmce=" 12345 ", medico_solicitante=" Médico Fictício ")

    assert resposta.status_code == 201
    registro = (await consultar(banco, select(NaoConformidade)))[0]
    assert registro.numero_cmce == "12345"
    assert registro.medico_solicitante == "Médico Fictício"


async def test_cmce_medico_e_detalhamento_sao_opcionais(api, banco):
    resposta = await devolver(api, SO_HP, numero_cmce="  ", detalhamento=None)

    assert resposta.status_code == 201
    registro = (await consultar(banco, select(NaoConformidade)))[0]
    assert registro.numero_cmce is None
    assert registro.medico_solicitante is None
    assert registro.detalhamento is None


async def test_motivo_outra_exige_detalhamento(api, banco):
    outra = await motivo_id(api, MOTIVO_OUTRA)

    sem_texto = await devolver(api, SO_HP, motivo_id=outra, detalhamento=None)
    so_espacos = await devolver(api, SO_HP, motivo_id=outra, detalhamento="   ")
    assert (sem_texto.status_code, so_espacos.status_code) == (422, 422)
    assert "detalhamento" in sem_texto.json()["detail"]
    assert await consultar(banco, select(NaoConformidade)) == []

    resposta = await devolver(api, SO_HP, motivo_id=outra, detalhamento=" Frasco vazando. ")
    assert resposta.status_code == 201
    assert (await consultar(banco, select(NaoConformidade)))[0].detalhamento == "Frasco vazando."


async def test_solicitacao_devolvida_recebida_depois_fica_resolvida(api, banco):
    await devolver(api, SO_HP)

    resposta = await receber(api, SO_HP, "HP")

    assert resposta.status_code == 201
    gravado = (await consultar(banco, select(Exame)))[0]
    registro = (await consultar(banco, select(NaoConformidade)))[0]
    assert registro.situacao == "RECEBIDA_DEPOIS"
    assert registro.exame_id == gravado.id
    assert registro.resolvida_por == USUARIO
    assert registro.resolvida_em is not None
    logs = await consultar(banco, select(AuditLog).where(AuditLog.acao == "RECEBER_EXAME"))
    assert json.loads(logs[0].dados_anteriores) == {
        "situacao": "DEVOLVIDA",
        "nao_conformidades_pendentes": [registro.id],
    }


async def test_receber_outro_tipo_nao_resolve_a_devolucao(api, banco):
    await devolver(api, CO_E_HP)

    await receber(api, CO_E_HP, "CO")

    registros = await consultar(banco, select(NaoConformidade).order_by(NaoConformidade.id))
    assert {registro.tipo_exame: registro.situacao for registro in registros} == {
        "CO": "RECEBIDA_DEPOIS",
        "HP": "AGUARDANDO_NOVA_AMOSTRA",
    }


async def test_nao_conformidade_com_motivo_invalido_retorna_422(api):
    resposta = await api.post(f"{URL}/{SO_HP}/nao-conformidades", json={"motivo_id": 9999})

    assert resposta.status_code == 422


async def test_nao_conformidade_de_solicitacao_ja_recebida_retorna_409(api):
    await receber(api, SO_HP, "HP")

    resposta = await devolver(api, SO_HP)

    assert resposta.status_code == 409
    assert numero(1) in resposta.json()["detail"]


async def test_motivos_iniciais_sao_os_14_da_planilha(api):
    motivos = (await api.get(f"{BASE}/motivos-nao-conformidade")).json()

    descricoes = [motivo["descricao"] for motivo in motivos]
    assert descricoes == MOTIVOS_INICIAIS
    assert len(descricoes) == 14
    assert descricoes[-1] == MOTIVO_OUTRA
    assert [motivo["descricao"] for motivo in motivos if motivo["exige_detalhamento"]] == [MOTIVO_OUTRA]


# --- Material sem solicitação ou sem etiqueta do AGHU ---
async def test_nao_conformidade_sem_solicitacao_guarda_a_identificacao(api, banco):
    resposta = await api.post(
        f"{BASE}/nao-conformidades",
        json={
            "identificacao_material": " Frasco de J.S., 3º andar, sem pedido ",
            "tipo_exame": "HP",
            "motivo_id": await motivo_id(api),
        },
    )

    assert resposta.status_code == 201
    assert resposta.json()["codigo"] is None
    assert resposta.json()["tipos"] == ["HP"]
    registro = (await consultar(banco, select(NaoConformidade)))[0]
    assert registro.codigo_solicitacao is None
    assert registro.identificacao_material == "Frasco de J.S., 3º andar, sem pedido"
    assert registro.tipo_exame == "HP"
    assert registro.situacao == "AGUARDANDO_NOVA_AMOSTRA"
    log = (await consultar(banco, select(AuditLog)))[0]
    assert log.acao == "REGISTRAR_NAO_CONFORMIDADE"


async def test_nao_conformidade_sem_solicitacao_aceita_tipo_desconhecido(api, banco):
    resposta = await api.post(
        f"{BASE}/nao-conformidades",
        json={"identificacao_material": "Frasco sem nome", "motivo_id": await motivo_id(api)},
    )

    assert resposta.status_code == 201
    assert (await consultar(banco, select(NaoConformidade)))[0].tipo_exame is None


@pytest.mark.parametrize(
    "extras,codigo_http",
    [
        ({"identificacao_material": ""}, 400),
        ({"identificacao_material": "   "}, 422),
        ({"identificacao_material": "Frasco", "tipo_exame": "XX"}, 400),
        ({}, 400),
    ],
)
async def test_nao_conformidade_sem_solicitacao_exige_identificacao(api, banco, extras, codigo_http):
    resposta = await api.post(f"{BASE}/nao-conformidades", json={"motivo_id": await motivo_id(api), **extras})

    assert resposta.status_code == codigo_http
    assert await consultar(banco, select(NaoConformidade)) == []


# --- Termo de não conformidade ---
async def test_termo_reune_os_exames_devolvidos_juntos(api):
    devolucao = (await devolver(api, CO_E_HP)).json()

    resposta = await api.get(f"{BASE}/nao-conformidades/{devolucao['id']}")

    assert resposta.status_code == 200
    termo = resposta.json()
    assert termo["tipos"] == ["CO", "HP"]
    assert termo["paciente"]["nome"] == "E.D.C."
    assert termo["origem"] == "Cirurgia"
    assert termo["motivo"] == MOTIVOS_INICIAIS[0]
    assert termo["termos_impressos"] == 0


async def test_impressao_do_termo_e_registrada_e_pode_ser_repetida(api, banco):
    devolucao = (await devolver(api, SO_HP)).json()
    rota = f"{BASE}/nao-conformidades/{devolucao['id']}/impressoes"

    primeira = await api.post(rota)
    segunda = await api.post(rota)

    assert (primeira.status_code, segunda.status_code) == (201, 201)
    assert (primeira.json()["reimpressao"], segunda.json()["reimpressao"]) == (False, True)
    assert (await api.get(f"{BASE}/nao-conformidades/{devolucao['id']}")).json()["termos_impressos"] == 2
    registros = await consultar(banco, select(Impressao))
    assert {(item.tipo, item.registrado_por) for item in registros} == {("TERMO_NC", USUARIO)}


async def test_termo_inexistente_retorna_404(api):
    assert (await api.get(f"{BASE}/nao-conformidades/9999")).status_code == 404
    assert (await api.post(f"{BASE}/nao-conformidades/9999/impressoes")).status_code == 404


# --- Recebimento concluído: etiquetas e ficha de trabalho (UC007, UC008) ---
async def exame_recebido(api: AsyncClient, codigo: str = SO_HP, tipo: str = "HP") -> Dict[str, Any]:
    """Recebe o exame e retorna o que a API devolveu sobre ele."""
    resposta = await receber(api, codigo, tipo)
    assert resposta.status_code == 201
    return resposta.json()["exames"][0]


async def test_dados_para_impressao_leem_o_paciente_do_aghu(api):
    recebido = await exame_recebido(api)

    resposta = await api.get(f"{BASE}/exames/{recebido['id']}")

    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["numero_interno"] == numero(1)
    assert dados["codigo_solicitacao"] == SO_HP
    assert dados["paciente"]["nome"] == "Z.Y.X."
    assert dados["informacoes_clinica"].startswith(TEXTO_CLINICO_DO_EXEMPLO)
    assert dados["especialidade"] == "CIRURGIA GERAL"
    assert [amostra["numero_amostra"] for amostra in dados["amostras"]] == [1]
    assert (dados["ficha_impressa"], dados["etiquetas_impressas"]) == (False, 0)


async def test_ficha_de_trabalho_so_e_impressa_uma_vez(api, banco):
    recebido = await exame_recebido(api)
    rota = f"{BASE}/exames/{recebido['id']}/impressoes"

    primeira = await api.post(rota, json={"tipo": "FICHA"})
    segunda = await api.post(rota, json={"tipo": "FICHA"})

    assert primeira.status_code == 201
    assert segunda.status_code == 409
    assert numero(1) in segunda.json()["detail"]
    assert (await api.get(f"{BASE}/exames/{recebido['id']}")).json()["ficha_impressa"] is True
    assert len(await consultar(banco, select(Impressao))) == 1


async def test_ficha_de_trabalho_e_do_exame_inteiro(api):
    recebido = await exame_recebido(api)

    resposta = await api.post(
        f"{BASE}/exames/{recebido['id']}/impressoes", json={"tipo": "FICHA", "numero_amostra": 1}
    )

    assert resposta.status_code == 422


async def test_etiquetas_podem_ser_reimpressas_uma_a_uma(api, banco):
    recebido = await exame_recebido(api, HP_TRES_AMOSTRAS)
    rota = f"{BASE}/exames/{recebido['id']}/impressoes"

    todas = await api.post(rota, json={"tipo": "ETIQUETA"})
    uma = await api.post(rota, json={"tipo": "ETIQUETA", "numero_amostra": 2})

    assert (todas.status_code, uma.status_code) == (201, 201)
    assert (todas.json()["reimpressao"], uma.json()["reimpressao"]) == (False, True)
    registros = await consultar(banco, select(Impressao).order_by(Impressao.id))
    assert registros[0].amostra_id is None
    amostra_2 = (await consultar(banco, select(Amostra).where(Amostra.numero_amostra == 2)))[0]
    assert registros[1].amostra_id == amostra_2.id
    assert (await api.get(f"{BASE}/exames/{recebido['id']}")).json()["etiquetas_impressas"] == 2


async def test_etiqueta_de_amostra_inexistente_retorna_404(api):
    recebido = await exame_recebido(api)

    resposta = await api.post(
        f"{BASE}/exames/{recebido['id']}/impressoes", json={"tipo": "ETIQUETA", "numero_amostra": 9}
    )

    assert resposta.status_code == 404


async def test_impressao_de_exame_inexistente_ou_tipo_invalido(api):
    recebido = await exame_recebido(api)

    assert (await api.get(f"{BASE}/exames/9999")).status_code == 404
    assert (await api.post(f"{BASE}/exames/9999/impressoes", json={"tipo": "FICHA"})).status_code == 404
    invalido = await api.post(f"{BASE}/exames/{recebido['id']}/impressoes", json={"tipo": "TERMO_NC"})
    assert invalido.status_code == 400


# --- Nº interno: sequência por prefixo e por ano (RF005) ---
async def test_numeros_sao_sequenciais_por_prefixo(api):
    primeiro = await receber(api, SO_HP, "HP")
    segundo = await receber(api, HP_TRES_AMOSTRAS, "HP")
    citologia = await receber(api, CG_LIQUIDO, "CG")

    assert primeiro.json()["exames"][0]["numero_interno"] == numero(1)
    assert segundo.json()["exames"][0]["numero_interno"] == numero(2)
    assert citologia.json()["exames"][0]["numero_interno"] == numero(1, "CG")


async def test_hpder_tem_sequencia_propria_hd(api, banco):
    dermato = await receber(api, CODIGO_6_DIGITOS, "HP")
    comum = await receber(api, SO_HP, "HP")

    assert dermato.json()["exames"][0]["numero_interno"] == numero(1, "HD")
    assert dermato.json()["exames"][0]["tipo"] == "HP"
    assert comum.json()["exames"][0]["numero_interno"] == numero(1)
    sequencias = await consultar(banco, select(SequenciaNumeroInterno))
    assert sorted(sequencia.tipo for sequencia in sequencias) == ["HD", "HP"]


async def test_numero_reinicia_na_virada_do_ano_de_recife(api, banco, monkeypatch):
    # 31/12/2026 às 22h em Recife ainda é 2026, embora já seja 2027 em UTC.
    monkeypatch.setattr(
        recebimento_controller, "_agora", lambda: datetime(2027, 1, 1, 1, 0, tzinfo=timezone.utc)
    )
    fim_de_ano = await receber(api, SO_HP, "HP")
    assert fim_de_ano.json()["exames"][0]["numero_interno"] == numero(1, ano=26)
    assert (await consultar(banco, select(Exame)))[0].ano == 2026

    monkeypatch.setattr(
        recebimento_controller, "_agora", lambda: datetime(2027, 1, 1, 1, 30, tzinfo=timezone.utc)
    )
    mesmo_ano = await receber(api, HP_TRES_AMOSTRAS, "HP")
    assert mesmo_ano.json()["exames"][0]["numero_interno"] == numero(2, ano=26)

    # 01/01/2027 às 00h30 em Recife: a sequência reinicia.
    monkeypatch.setattr(
        recebimento_controller, "_agora", lambda: datetime(2027, 1, 1, 3, 30, tzinfo=timezone.utc)
    )
    ano_novo = await receber(api, COM_LACUNAS, "HP")
    assert ano_novo.json()["exames"][0]["numero_interno"] == numero(1, ano=27)
    anos = sorted(item.ano for item in await consultar(banco, select(Exame)))
    assert anos == [2026, 2026, 2027]


async def test_dois_tipos_geram_um_numero_por_tipo(api):
    resposta = await receber(api, CO_E_HP, "CO", "HP")

    assert resposta.status_code == 201
    assert sorted(item["numero_interno"] for item in resposta.json()["exames"]) == [
        numero(1, "CO"),
        numero(1),
    ]


async def test_tres_tipos_geram_tres_numeros(api):
    resposta = await receber(api, TRES_BANCADAS, "CCV", "CG", "HP")

    assert resposta.status_code == 201
    assert sorted(item["numero_interno"] for item in resposta.json()["exames"]) == [
        numero(1, "CG"),
        numero(1, "CV"),
        numero(1),
    ]


async def test_duas_siglas_no_mesmo_tipo_ficam_em_um_exame(api, banco):
    resposta = await receber(api, DUAS_SIGLAS_NO_HP, "HP")

    assert [item["numero_interno"] for item in resposta.json()["exames"]] == [numero(1)]
    amostras = await consultar(banco, select(Amostra).order_by(Amostra.numero_amostra))
    assert [item.sigla_exame for item in amostras] == ["APECR", "MBIOP"]


async def test_tipo_nao_escolhido_nao_consome_numero_e_pode_ser_recebido_depois(api, banco):
    so_co = await receber(api, CO_E_HP, "CO")
    assert [item["numero_interno"] for item in so_co.json()["exames"]] == [numero(1, "CO")]
    sequencias = await consultar(banco, select(SequenciaNumeroInterno))
    assert [sequencia.tipo for sequencia in sequencias] == ["CO"]

    consulta = (await api.get(f"{URL}/{CO_E_HP}")).json()
    assert bloco(consulta, "CO")["recebivel"] is False
    assert bloco(consulta, "CO")["recebido"]["numero_interno"] == numero(1, "CO")
    assert bloco(consulta, "HP")["recebivel"] is True

    hp = await receber(api, CO_E_HP, "HP")
    assert hp.json()["exames"][0]["numero_interno"] == numero(1)


async def test_ihq_usa_tipo_ihq_e_numero_ih(api, banco):
    resposta = await receber(api, IHQ, "IHQ")

    assert resposta.json()["exames"][0]["numero_interno"] == numero(1, "IH")
    assert resposta.json()["exames"][0]["tipo"] == "IHQ"
    assert (await consultar(banco, select(Exame)))[0].prefixo == "IH"


async def test_recebimento_duplicado_retorna_409_e_nao_consome_numero(api, banco):
    await receber(api, SO_HP, "HP")

    resposta = await receber(api, SO_HP, "HP")

    assert resposta.status_code == 409
    assert numero(1) in resposta.json()["detail"]
    sequencia = (await consultar(banco, select(SequenciaNumeroInterno)))[0]
    assert sequencia.ultimo_numero == 1


# --- Simultaneidade ---
class ProviderDeCarga(SolicitacaoProviderInterface):
    """Gera uma solicitação HP para qualquer código, para simular muitos recebimentos."""

    async def obter_solicitacao_por_codigo(self, codigo: str) -> Optional[Dict[str, Any]]:
        """Retorna uma solicitação fictícia com uma amostra HP."""
        return await ProviderFixo([item_fixo()]).obter_solicitacao_por_codigo(codigo)

    async def listar_solicitacoes(self, *_: Any) -> Dict[str, Any]:
        """A carga não usa a lista."""
        return {"total": 0, "solicitacoes": []}


@pytest.fixture
def provider_de_carga():
    """Troca o provider de solicitações pelo gerador de carga."""
    app.dependency_overrides[_get_solicitacao_csv_provider] = ProviderDeCarga
    yield
    app.dependency_overrides.pop(_get_solicitacao_csv_provider, None)


async def test_50_recebimentos_simultaneos_nao_repetem_nem_pulam_numeros(api, banco, provider_de_carga):
    respostas = await asyncio.gather(*[receber(api, str(9100000 + indice), "HP") for indice in range(50)])

    assert [resposta.status_code for resposta in respostas] == [201] * 50
    numeros = sorted(resposta.json()["exames"][0]["numero_interno"] for resposta in respostas)
    assert numeros == [numero(sequencial) for sequencial in range(1, 51)]
    sequencia = (await consultar(banco, select(SequenciaNumeroInterno)))[0]
    assert sequencia.ultimo_numero == 50
    assert len(await consultar(banco, select(AuditLog))) == 50


async def test_50_leituras_simultaneas_da_mesma_etiqueta_geram_um_so_exame(api, banco, provider_de_carga):
    respostas = await asyncio.gather(*[receber(api, "9100000", "HP") for _ in range(50)])

    codigos = sorted(resposta.status_code for resposta in respostas)
    assert codigos == [201] + [409] * 49
    assert len(await consultar(banco, select(Exame))) == 1
    sequencia = (await consultar(banco, select(SequenciaNumeroInterno)))[0]
    assert sequencia.ultimo_numero == 1


# --- Autenticação ---
@pytest.mark.parametrize(
    "metodo,rota",
    [
        ("GET", f"{BASE}/motivos-nao-conformidade"),
        ("GET", f"{BASE}/procedimentos-hp"),
        ("GET", URL),
        ("GET", f"{BASE}/busca?codigo={SO_HP}"),
        ("GET", f"{URL}/{SO_HP}"),
        ("POST", f"{URL}/{SO_HP}/recebimentos"),
        ("POST", f"{URL}/{SO_HP}/nao-conformidades"),
        ("POST", f"{BASE}/nao-conformidades"),
        ("GET", f"{BASE}/nao-conformidades/1"),
        ("POST", f"{BASE}/nao-conformidades/1/impressoes"),
        ("GET", f"{BASE}/exames/1"),
        ("POST", f"{BASE}/exames/1/impressoes"),
    ],
)
async def test_requisicao_sem_token_recebe_401(anonimo, metodo, rota):
    resposta = await anonimo.request(metodo, rota, json={})

    assert resposta.status_code == 401


# --- Auditoria ---
async def test_recebimento_gera_auditoria_completa(api, banco):
    await receber(api, SO_HP, "HP")

    logs = await consultar(banco, select(AuditLog))
    assert len(logs) == 1
    log = logs[0]
    assert log.usuario == USUARIO
    assert log.categoria == "NEGOCIO_CLINICO"
    assert log.acao == "RECEBER_EXAME"
    assert log.ip_origem == "127.0.0.1"
    assert json.loads(log.dados_anteriores) == {"situacao": "AGUARDANDO", "nao_conformidades_pendentes": []}
    novos = json.loads(log.dados_novos)
    assert novos["numero_interno"] == numero(1)
    assert novos["tipo"] == "HP"
    assert novos["amostras"] == [1]
    assert novos["quantidade_pecas"] == DADOS_HP["quantidade_pecas"]
    assert novos["urgente"] is False
    assert novos["checklist"] == CHECKLIST


async def test_nao_conformidade_gera_auditoria_completa(api, banco):
    await devolver(api, SO_HP, numero_cmce="12345")

    logs = await consultar(banco, select(AuditLog))
    assert len(logs) == 1
    log = logs[0]
    assert log.categoria == "NEGOCIO_CLINICO"
    assert log.acao == "REGISTRAR_NAO_CONFORMIDADE"
    assert log.ip_origem == "127.0.0.1"
    assert log.dados_anteriores is None
    novos = json.loads(log.dados_novos)
    assert novos["situacao"] == "AGUARDANDO_NOVA_AMOSTRA"
    assert novos["tipo_exame"] == "HP"
    assert novos["detalhamento"] == "Frasco sem etiqueta."
    assert novos["numero_cmce"] == "12345"


async def test_dois_tipos_geram_uma_auditoria_por_exame(api, banco):
    await receber(api, CO_E_HP, "CO", "HP")

    total = await consultar(banco, select(func.count()).select_from(AuditLog))
    assert total == [2]


async def test_mutacao_recusada_nao_gera_auditoria(api, banco):
    await receber(api, SO_HP, exame("HP", checklist=None))

    assert await consultar(banco, select(AuditLog)) == []


# --- Leitura da view: CSV e Postgres ---
async def test_csv_de_exemplo_tem_o_cabecalho_da_view():
    cabecalho = CSV_EXEMPLO.read_text(encoding="utf-8").splitlines()[0]

    assert tuple(cabecalho.split(",")) == COLUNAS_VIEW


async def test_csv_sem_coluna_obrigatoria_retorna_503(tmp_path):
    arquivo = tmp_path / "invalido.csv"
    arquivo.write_text("codigo_solicitacao,numero_amostra\n9000101,1\n", encoding="utf-8")

    with pytest.raises(HTTPException) as erro:
        await SolicitacaoCsvProvider(str(arquivo)).obter_solicitacao_por_codigo("9000101")

    assert erro.value.status_code == 503
    assert "layout" in erro.value.detail


async def test_csv_inexistente_levanta_erro_claro(tmp_path):
    with pytest.raises(RuntimeError):
        SolicitacaoCsvProvider(str(tmp_path / "nao_existe.csv"))


@pytest.mark.parametrize(
    "valor,esperado",
    [
        ("9º  SUL", "9º SUL"),
        ("UAP: HISTOPATOLÓGICO​", "UAP: HISTOPATOLÓGICO"),
        ("  texto​  com ﻿ lixo ", "texto com lixo"),
        ("", ""),
        (None, ""),
    ],
)
async def test_texto_do_aghu_e_limpo(valor, esperado):
    assert limpar_texto(valor) == esperado


@pytest.mark.parametrize(
    "valor,esperado",
    [
        ("Linha 1\nLinha 2", "Linha 1\nLinha 2"),
        ("  Linha  1 \r\n\r\n\u200bLinha 2\r\n", "Linha 1\nLinha 2"),
        ("   ", ""),
        (None, ""),
    ],
)
async def test_informacoes_clinicas_preservam_as_quebras_de_linha(valor, esperado):
    assert limpar_texto_com_linhas(valor) == esperado


async def test_solicitacao_montada_mantem_as_linhas_do_texto_clinico():
    solicitacao = montar_solicitacao([linha_da_view(informacoes_clinica="Linha 1\r\nLinha 2  fim")])

    assert solicitacao["informacoes_clinica"] == "Linha 1\nLinha 2 fim"


@pytest.mark.parametrize(
    "valor,esperado",
    [
        ("31/12/1980", "1980-12-31"),
        (date(1980, 12, 31), "1980-12-31"),
        (datetime(1980, 12, 31, 8, 0), "1980-12-31"),
        ("", None),
        (None, None),
        ("31/02/1980", None),
        ("1980-12-31", None),
    ],
)
async def test_data_do_aghu_e_convertida(valor, esperado):
    assert converter_data(valor) == esperado


class SessaoFalsa:
    """Imita a sessão do banco do AGHU, devolvendo linhas da view com tipos do Postgres."""

    def __init__(self, linhas: List[Dict[str, Any]]) -> None:
        """Guarda as linhas que a consulta deve devolver."""
        self.linhas = linhas
        self.sql = ""
        self.parametros: Dict[str, Any] = {}

    async def execute(self, sql: Any, parametros: Dict[str, Any]) -> "SessaoFalsa":
        """Registra a consulta e devolve a própria sessão como resultado."""
        self.sql = str(sql)
        self.parametros = parametros
        return self

    def mappings(self) -> "SessaoFalsa":
        """Imita Result.mappings()."""
        return self

    def all(self) -> List[Dict[str, Any]]:
        """Imita MappingResult.all()."""
        return self.linhas

    def scalar_one(self) -> int:
        """Imita Result.scalar_one() na contagem, com um total fixo."""
        return 42


def linha_da_view(**valores: Any) -> Dict[str, Any]:
    """Monta uma linha da view com os tipos do Postgres."""
    return {
        "codigo_solicitacao": 9000101,
        "numero_amostra": 2,
        "cod_status_item": "CO",
        "status_item_exame": "COLETADO",
        "data_solicitacao": date(2026, 3, 2),
        "nome_paciente": "Z.Y.X.",
        "data_nascimento": date(1980, 5, 14),
        "prontuario": None,
        "especialidade": None,
        "convenio": "SUS",
        "origem": "Paciente Externo",
        "unidade": "UAP: HISTOPATOLÓGICO​",
        "codigo_lab": 207,
        "informacoes_clinica": None,
        "sigla_exame": "APECR",
        "nome_exame": "ANATOMOPATOLÓGICO",
        "descricao_material": None,
        **valores,
    }


async def test_provider_postgres_lista_com_filtros_e_paginacao():
    sessao = SessaoFalsa(
        [
            linha_da_view(codigo_solicitacao=9000102, numero_amostra=1),
            linha_da_view(codigo_solicitacao=9000102, numero_amostra=2),
            linha_da_view(codigo_solicitacao=9000101, numero_amostra=1),
        ]
    )

    resultado = await SolicitacaoPostgresProvider(sessao).listar_solicitacoes(3, 10, ["CO"], ["207"])

    assert resultado["total"] == 42
    assert [item["codigo"] for item in resultado["solicitacoes"]] == ["9000102", "9000101"]
    assert len(resultado["solicitacoes"][0]["itens"]) == 2
    assert "vw_solicitacao" in sessao.sql
    assert sessao.parametros == {
        "codigos_lab": ["207"],
        "filtrar_status": True,
        "codigos_status": ["CO"],
        "itens_recebidos": [],
        "filtro_codigo": None,
        "filtro_data": None,
        "filtro_paciente": None,
        "filtro_prontuario": None,
        "filtro_origem": None,
        "filtro_clinica": None,
        "filtrar_bancada": False,
        "codigos_lab_filtro": [],
        "codigos_lab_urgentes": [],
        "codigos_excluidas": [],
        "ordenar_por": None,
        "direcao": "asc",
        "limite": 10,
        "deslocamento": 20,
    }
    
async def test_provider_postgres_le_a_view_com_parametro_e_tipos_nativos():
    sessao = SessaoFalsa([linha_da_view()])

    solicitacao = await SolicitacaoPostgresProvider(sessao).obter_solicitacao_por_codigo("9000101")

    assert "vw_solicitacao" in sessao.sql
    assert sessao.parametros == {"codigo": "9000101"}
    assert solicitacao["codigo"] == "9000101"
    assert solicitacao["data_nascimento"] == "1980-05-14"
    assert solicitacao["prontuario"] is None
    assert solicitacao["unidade"] == "UAP: HISTOPATOLÓGICO"
    assert solicitacao["itens"][0]["codigo_lab"] == "207"
    assert solicitacao["itens"][0]["numero_amostra"] == 2


async def test_montar_solicitacao_sem_linhas_retorna_none():
    assert montar_solicitacao([]) is None


# --- RN-01: AGHU somente leitura ---
async def test_sql_de_solicitacao_nao_tem_comando_de_escrita():
    pasta = Path(__file__).parent.parent / "src" / "providers" / "sql" / "solicitacao"
    arquivos = list(pasta.glob("*.sql"))
    assert arquivos

    for arquivo in arquivos:
        sql = re.sub(r"--[^\n]*|/\*.*?\*/", "", arquivo.read_text(encoding="utf-8"), flags=re.DOTALL)
        assert not re.search(
            r"\b(INSERT|UPDATE|DELETE|MERGE|DROP|ALTER|TRUNCATE|CREATE)\b", sql, re.IGNORECASE
        ), arquivo.name



# --- Etiqueta não encontrada (404) x falha técnica (503) ---
class ProviderIndisponivel(SolicitacaoProviderInterface):
    """Simula o AGHU fora do ar: a leitura falha em vez de devolver None."""

    async def obter_solicitacao_por_codigo(self, codigo: str) -> Optional[Dict[str, Any]]:
        """Levanta o 503 que os providers reais usam para falhas de leitura."""
        raise HTTPException(status_code=503, detail="Não foi possível ler os dados de solicitações do AGHU.")

    async def listar_solicitacoes(self, *_: Any) -> Dict[str, Any]:
        """Não é usada nestes testes."""
        raise HTTPException(status_code=503, detail="indisponível")


async def test_falha_de_leitura_do_aghu_retorna_503_e_nao_404(api):
    app.dependency_overrides[_get_solicitacao_csv_provider] = ProviderIndisponivel
    try:
        resposta = await api.get(f"{URL}/{SO_HP}")
    finally:
        app.dependency_overrides.pop(_get_solicitacao_csv_provider, None)

    assert resposta.status_code == 503
    assert "AGHU" in resposta.json()["detail"]


async def test_amostra_inexistente_tem_mensagem_propria(api):
    resposta = await api.get(f"{URL}/{HP_TRES_AMOSTRAS}-9")

    assert resposta.status_code == 404
    assert resposta.json()["detail"] == f"Amostra 9 não encontrada na solicitação {HP_TRES_AMOSTRAS}."


async def test_codigo_inexistente_mantem_mensagem_de_solicitacao(api):
    resposta = await api.get(f"{URL}/9999999")

    assert resposta.json()["detail"] == "Solicitação 9999999 não encontrada no AGHU."


async def test_recebimento_de_etiqueta_inexistente_retorna_404_sem_gravar(api, banco):
    resposta = await receber(api, "9999999", "HP")

    assert resposta.status_code == 404
    assert await consultar(banco, select(Exame)) == []


class SessaoSemConexao:
    """Sessão cujo `execute` falha como uma conexão recusada, sem ser um SQLAlchemyError."""

    async def execute(self, *_: Any, **__: Any) -> Any:
        """Simula o servidor do AGHU recusando a conexão."""
        raise ConnectionRefusedError("recusada")


async def test_postgres_sem_conexao_retorna_503_e_nao_none():
    provider = SolicitacaoPostgresProvider(session=SessaoSemConexao())

    with pytest.raises(HTTPException) as erro:
        await provider.obter_solicitacao_por_codigo("9000101")

    assert erro.value.status_code == 503



# --- Fila de prioridade para urgências ---
async def test_urgentes_vem_primeiro_em_todas_as_paginas(api):
    primeira = (await api.get(f"{URL}?pagina=1&por_pagina=1&somente_recebiveis=false")).json()
    segunda = (await api.get(f"{URL}?pagina=2&por_pagina=1&somente_recebiveis=false")).json()
    terceira = (await api.get(f"{URL}?pagina=3&por_pagina=1&somente_recebiveis=false")).json()

    assert primeira["solicitacoes"][0]["codigo"] == CO
    assert segunda["solicitacoes"][0]["codigo"] == CO_E_HP
    assert terceira["solicitacoes"][0]["urgente"] is False


async def test_lista_marca_urgencia_com_a_mesma_regra_do_detalhe(api):
    linhas = {
        item["codigo"]: item
        for item in (await api.get(f"{URL}?por_pagina=100&somente_recebiveis=false")).json()["solicitacoes"]
    }

    assert linhas[CO]["urgente"] is True
    assert linhas[SO_HP]["urgente"] is False
    assert (await api.get(f"{URL}/{CO}")).json()["urgente"] is True
    assert (await api.get(f"{URL}/{SO_HP}")).json()["urgente"] is False


async def test_hp_gravado_como_urgente_destaca_a_linha_sem_furar_a_fila(api):
    await receber(api, SO_HP, exame("HP", urgente=True))

    solicitacoes = (await api.get(f"{URL}?por_pagina=100&somente_recebiveis=false")).json()["solicitacoes"]
    codigos = [item["codigo"] for item in solicitacoes]
    linhas = {item["codigo"]: item for item in solicitacoes}

    assert linhas[SO_HP]["urgente"] is True
    assert codigos[:2] == [CO, CO_E_HP]


async def test_co_ja_recebido_perde_a_prioridade_mas_continua_marcado(api):
    resposta = await receber(api, CO, "CO")
    assert resposta.status_code == 201

    solicitacoes = (await api.get(f"{URL}?por_pagina=100&somente_recebiveis=false")).json()["solicitacoes"]
    codigos = [item["codigo"] for item in solicitacoes]
    linha_co = next(item for item in solicitacoes if item["codigo"] == CO)

    assert codigos[0] == CO_E_HP
    assert codigos.index(CO) > 1
    assert linha_co["urgente"] is True


async def test_provider_postgres_envia_os_parametros_de_prioridade():
    sessao = SessaoFalsa([linha_da_view()])

    await SolicitacaoPostgresProvider(sessao).listar_solicitacoes(
        1, 10, None, ["205", "207"], ["205"], ["9000105"]
    )

    assert sessao.parametros["codigos_lab_urgentes"] == ["205"]
    assert sessao.parametros["codigos_excluidas"] == ["9000105"]
    assert "prioridade DESC" in sessao.sql


# --- Filtros por coluna e ordenação pelos cabeçalhos ---
async def todas_as_solicitacoes(api, consulta: str = "") -> List[Dict[str, Any]]:
    """Busca a lista inteira numa só página, com a consulta extra informada."""
    resposta = await api.get(f"{URL}?por_pagina=100&somente_recebiveis=false{consulta}")
    assert resposta.status_code == 200
    return resposta.json()["solicitacoes"]


async def test_filtro_por_coluna_vale_para_todas_as_paginas_e_para_o_total(api):
    todas = await todas_as_solicitacoes(api)
    esperados = [item["codigo"] for item in todas if "ambul" in item["origem"].lower()]
    assert 2 < len(esperados) < len(todas)

    encontrados = []
    pagina = 1
    while True:
        corpo = (
            await api.get(f"{URL}?pagina={pagina}&por_pagina=2&somente_recebiveis=false&filtro_origem=AMBUL")
        ).json()
        encontrados += [item["codigo"] for item in corpo["solicitacoes"]]
        if pagina >= corpo["total_paginas"]:
            break
        pagina += 1

    assert corpo["total"] == len(esperados)
    assert encontrados == esperados


async def test_filtros_de_colunas_diferentes_se_combinam(api):
    todas = await todas_as_solicitacoes(api)
    esperados = [
        item["codigo"]
        for item in todas
        if "ambul" in item["origem"].lower() and "derma" in f"{item['especialidade']} {item['unidade']}".lower()
    ]

    filtradas = await todas_as_solicitacoes(api, "&filtro_origem=ambul&filtro_clinica=derma")

    assert [item["codigo"] for item in filtradas] == esperados
    assert 0 < len(esperados) < len(await todas_as_solicitacoes(api, "&filtro_origem=ambul"))


async def test_filtro_por_dia_e_por_codigo(api):
    todas = await todas_as_solicitacoes(api)
    dia = todas[0]["data_solicitacao"]

    do_dia = await todas_as_solicitacoes(api, f"&filtro_data={dia}")
    por_codigo = await todas_as_solicitacoes(api, f"&filtro_codigo={CO}")

    assert do_dia and {item["data_solicitacao"] for item in do_dia} == {dia}
    assert [item["codigo"] for item in por_codigo] == [CO]


async def test_filtro_por_bancada_nao_diferencia_maiusculas_e_ignora_bancada_desconhecida(api):
    com_co = await todas_as_solicitacoes(api, "&filtro_bancada=co")
    sem_bancada = await todas_as_solicitacoes(api, "&filtro_bancada=XYZ")

    assert [item["codigo"] for item in com_co] == [CO, CO_E_HP]
    assert all("CO" in item["bancadas"] for item in com_co)
    assert sem_bancada == []


async def test_filtro_sem_resultado_e_texto_malicioso_voltam_lista_vazia(api):
    resposta = await api.get(f"{URL}?filtro_paciente=%27%3B%20DROP%20TABLE%20exames%3B--")

    assert resposta.status_code == 200
    assert resposta.json()["solicitacoes"] == [] and resposta.json()["total"] == 0


@pytest.mark.parametrize("coluna", ["paciente", "origem"])
async def test_ordenar_por_coluna_de_texto_nas_duas_direcoes(api, coluna):
    crescente = await todas_as_solicitacoes(api, f"&ordenar_por={coluna}&direcao=asc")
    decrescente = await todas_as_solicitacoes(api, f"&ordenar_por={coluna}&direcao=desc")

    chave = (lambda item: item["paciente"]["nome"].casefold()) if coluna == "paciente" else (
        lambda item: item["origem"].casefold()
    )
    assert [chave(item) for item in crescente] == sorted(chave(item) for item in crescente)
    assert [chave(item) for item in decrescente] == sorted((chave(item) for item in decrescente), reverse=True)
    assert {item["codigo"] for item in crescente} == {item["codigo"] for item in decrescente}


async def test_ordenar_por_codigo_e_por_data(api):
    por_codigo = await todas_as_solicitacoes(api, "&ordenar_por=codigo&direcao=desc")
    por_data = await todas_as_solicitacoes(api, "&ordenar_por=data&direcao=asc")

    codigos = [int(item["codigo"]) for item in por_codigo]
    datas = [item["data_solicitacao"] for item in por_data]
    assert codigos == sorted(codigos, reverse=True)
    assert datas == sorted(datas)


async def test_ordenacao_escolhida_vale_no_lugar_da_prioridade_de_urgencia(api):
    padrao = await todas_as_solicitacoes(api)
    por_data = await todas_as_solicitacoes(api, "&ordenar_por=data&direcao=desc")

    assert [item["codigo"] for item in padrao[:2]] == [CO, CO_E_HP]
    datas = [item["data_solicitacao"] for item in por_data]
    assert datas == sorted(datas, reverse=True)
    assert [item["codigo"] for item in por_data[:2]] != [CO, CO_E_HP]


async def test_ordenacao_e_filtro_juntos_mantem_a_paginacao_consistente(api):
    todas = await todas_as_solicitacoes(api, "&ordenar_por=paciente&direcao=asc&filtro_origem=e")
    primeira = (await api.get(f"{URL}?por_pagina=3&ordenar_por=paciente&direcao=asc&filtro_origem=e")).json()
    segunda = (await api.get(f"{URL}?pagina=2&por_pagina=3&ordenar_por=paciente&direcao=asc&filtro_origem=e")).json()

    codigos = [item["codigo"] for item in primeira["solicitacoes"] + segunda["solicitacoes"]]
    assert codigos == [item["codigo"] for item in todas][:6]
    assert primeira["total"] == len(todas)


@pytest.mark.parametrize(
    "consulta", ["ordenar_por=situacao", "direcao=cima", "filtro_data=ontem", "filtro_paciente=" + "x" * 81]
)
async def test_consulta_invalida_da_lista_retorna_400(api, consulta):
    resposta = await api.get(f"{URL}?{consulta}")

    assert resposta.status_code == 400
    assert isinstance(resposta.json()["detail"], str)


async def test_provider_postgres_envia_filtros_e_ordenacao_como_parametros():
    sessao = SessaoFalsa([linha_da_view()])
    texto = "x'; DROP TABLE vw_solicitacao;--"

    await SolicitacaoPostgresProvider(sessao).listar_solicitacoes(
        1,
        10,
        None,
        ["207"],
        [],
        [],
        {
            "filtros": {"paciente": texto, "data": "2026-03-02"},
            "codigos_lab_filtro": ["207"],
            "ordenar_por": "paciente",
            "direcao": "desc",
        },
    )

    assert sessao.parametros["filtro_paciente"] == texto
    assert sessao.parametros["filtro_data"] == date(2026, 3, 2)
    assert sessao.parametros["filtrar_bancada"] is True
    assert (sessao.parametros["ordenar_por"], sessao.parametros["direcao"]) == ("paciente", "desc")
    assert "DROP TABLE" not in sessao.sql

async def test_provider_postgres_envia_os_itens_recebidos_como_parametro():
    sessao = SessaoFalsa([linha_da_view()])

    await SolicitacaoPostgresProvider(sessao).listar_solicitacoes(
        1, 10, ["CO"], ["207"], [], [], {"itens_recebidos": ["9000101:207"]}
    )

    assert sessao.parametros["itens_recebidos"] == ["9000101:207"]
    assert "= ANY(:itens_recebidos)" in sessao.sql
