"""Testes da Congelação com fluxo próprio (RF020, RF024, UC014)."""
import json
from typing import Any, Dict, List, Optional

import pytest
from sqlalchemy import select

from src.dependencies import _get_solicitacao_csv_provider
from src.main import app
from src.models.audit_log import AuditLog
from src.models.exame import Congelacao, Exame
from src.providers.implementations.solicitacao_mapeamento import montar_solicitacao
from src.providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface
from tests.test_recebimento import (  # noqa: F401 (fixtures usadas pelos testes)
    CO,
    CO_E_HP,
    SO_HP,
    USUARIO,
    anonimo,
    api,
    banco,
    consultar,
    csv_de_exemplo,
    numero,
    receber,
    relogio_fixo,
)

pytestmark = pytest.mark.asyncio

BASE = "/api/congelacao"
DADOS_COMPLETOS = {
    "residente_id": "residente.plantao",
    "patologista_id": "patologista.resp",
    "qtde_laminas": 2,
    "laudo_texto": "Margem livre de neoplasia.",
}


async def receber_co(api: Any, codigo: str = CO) -> int:
    """Recebe o CO da solicitação e devolve o id do exame."""
    resposta = await receber(api, codigo, "CO")
    assert resposta.status_code == 201, resposta.text
    return next(item["id"] for item in resposta.json()["exames"] if item["tipo"] == "CO")


async def preencher_e_marcar(api: Any, exame_id: int) -> None:
    """Preenche a congelação e marca o laudo como registrado no AGHU."""
    assert (await api.put(f"{BASE}/exames/{exame_id}", json=DADOS_COMPLETOS)).status_code == 200
    marcado = await api.put(f"{BASE}/exames/{exame_id}/laudo-registrado-aghu", json={"registrado": True})
    assert marcado.status_code == 200


async def acoes_de_auditoria(banco: Any) -> List[str]:
    """Ações registradas em `audit_logs`, na ordem."""
    return [log.acao for log in await consultar(banco, select(AuditLog).order_by(AuditLog.id))]


# --- Recebimento do CO ---
async def test_co_recebido_entra_na_fila_da_congelacao_urgente(api, banco):
    exame_id = await receber_co(api)

    gravado = (await consultar(banco, select(Exame).where(Exame.id == exame_id)))[0]
    assert gravado.etapa_atual == "CONGELACAO"
    assert gravado.urgente is True
    assert gravado.numero_interno == numero(1, "CO")
    congelacao = (await consultar(banco, select(Congelacao)))[0]
    assert congelacao.exame_id == exame_id
    assert congelacao.laudo_copiado_aghu is False

    fila = (await api.get(f"{BASE}/fila")).json()
    assert [item["numero_interno"] for item in fila] == [numero(1, "CO")]
    assert fila[0]["urgente"] is True
    assert fila[0]["etapa_atual"] == "CONGELACAO"


async def test_co_nao_passa_por_macroscopia_nem_processamento(api, banco):
    """Com CO e HP na mesma solicitação, só o CO vai para a Congelação; o HP segue o caminho dele."""
    await receber(api, CO_E_HP, "CO", "HP")

    etapas = {exame.tipo: exame.etapa_atual for exame in await consultar(banco, select(Exame))}
    assert etapas == {"CO": "CONGELACAO", "HP": "RECEPCAO"}
    assert len(await consultar(banco, select(Congelacao))) == 1


async def test_exame_que_nao_e_co_nao_entra_na_fila(api, banco):
    await receber(api, SO_HP, "HP")

    assert (await api.get(f"{BASE}/fila")).json() == []
    assert await consultar(banco, select(Congelacao)) == []


async def test_fila_ordena_do_recebido_ha_mais_tempo(api):
    await receber_co(api, CO)
    await receber_co(api, CO_E_HP)

    fila = (await api.get(f"{BASE}/fila")).json()

    assert [item["codigo_solicitacao"] for item in fila] == [CO, CO_E_HP]
    assert [item["numero_interno"] for item in fila] == [numero(1, "CO"), numero(2, "CO")]


async def test_nova_margem_e_um_novo_co_pelo_recebimento_normal(api):
    """A nova margem chega como outra solicitação do AGHU e vira outro CO, com o próximo número."""
    await receber_co(api, CO)
    await receber_co(api, CO_E_HP)

    assert len((await api.get(f"{BASE}/fila")).json()) == 2


# --- Tela do CO ---
class ProviderComSexo(SolicitacaoProviderInterface):
    """Solicitação de CO com a coluna opcional `sexo`, que o CSV exportado ainda não traz."""

    def __init__(self, sexo: Optional[str]) -> None:
        """Guarda o sexo devolvido pelo AGHU."""
        self.sexo = sexo

    async def obter_solicitacao_por_codigo(self, codigo: str) -> Optional[Dict[str, Any]]:
        """Monta a solicitação pelo mesmo mapeamento dos providers reais."""
        linha = {
            "codigo_solicitacao": codigo,
            "numero_amostra": "1",
            "cod_status_item": "CO",
            "status_item_exame": "COLETADO",
            "data_solicitacao": "04/03/2026",
            "nome_paciente": "N.M.L.",
            "data_nascimento": "11/11/1958",
            "sexo": self.sexo,
            "prontuario": "99000105",
            "especialidade": "CIRURGIA ONCOLOGICA",
            "convenio": "SUS",
            "origem": "Cirurgia",
            "unidade": "BLOCO CIRÚRGICO",
            "codigo_lab": "205",
            "informacoes_clinica": None,
            "sigla_exame": "CONGE",
            "nome_exame": "AP- EXAME TRANSOPERATÓRIO DE CONGELAÇÃO (PATOLOGIA)",
            "descricao_material": "Margem fictícia",
        }
        return montar_solicitacao([linha])

    async def listar_solicitacoes(self, *_: Any) -> Dict[str, Any]:
        """Não usado nestes testes."""
        return {"total": 0, "solicitacoes": []}


async def test_tela_do_co_mostra_os_dados_do_aghu_so_para_leitura(api, banco):
    exame_id = await receber_co(api)
    app.dependency_overrides[_get_solicitacao_csv_provider] = lambda: ProviderComSexo("F")
    try:
        dados = (await api.get(f"{BASE}/exames/{exame_id}")).json()
    finally:
        app.dependency_overrides.pop(_get_solicitacao_csv_provider, None)

    assert dados["numero_interno"] == numero(1, "CO")
    assert dados["codigo_solicitacao"] == CO
    assert dados["aghu"] == {
        "nome_paciente": "N.M.L.",
        "prontuario": "99000105",
        "sexo": "F",
        "data_solicitacao": "2026-03-04",
    }
    assert dados["amostras"][0]["descricao_material"] == "Margem fictícia"
    assert [etapa["rotulo"] for etapa in dados["etapas"]] == [
        "Recepção",
        "Congelação",
        "Laudo",
        "Copiado para o AGHU",
    ]
    assert [etapa["feita"] for etapa in dados["etapas"]] == [True, False, False, False]
    # Nome e sexo não são gravados no banco local.
    colunas = Congelacao.__table__.columns.keys() + Exame.__table__.columns.keys()
    assert "sexo" not in colunas and "nome_paciente" not in colunas


async def test_csv_sem_coluna_de_sexo_mostra_sexo_vazio(api):
    exame_id = await receber_co(api)

    dados = (await api.get(f"{BASE}/exames/{exame_id}")).json()

    assert dados["aghu"]["sexo"] is None
    assert dados["aghu"]["nome_paciente"] == "N.M.L."


async def test_exame_que_nao_e_co_responde_404(api):
    resposta = await receber(api, SO_HP, "HP")
    exame_id = resposta.json()["exames"][0]["id"]

    assert (await api.get(f"{BASE}/exames/{exame_id}")).status_code == 404
    assert (await api.get(f"{BASE}/exames/999")).status_code == 404


async def test_rotas_exigem_token(anonimo):
    assert (await anonimo.get(f"{BASE}/fila")).status_code == 401
    assert (await anonimo.post(f"{BASE}/exames/1/conclusao")).status_code == 401


# --- Dados, laudo e marcação do AGHU ---
async def test_grava_residente_patologista_laminas_e_laudo_com_auditoria(api, banco):
    exame_id = await receber_co(api)

    resposta = await api.put(f"{BASE}/exames/{exame_id}", json=DADOS_COMPLETOS)

    assert resposta.status_code == 200
    dados = resposta.json()
    assert {chave: dados[chave] for chave in DADOS_COMPLETOS} == DADOS_COMPLETOS
    assert [etapa["feita"] for etapa in dados["etapas"]] == [True, True, True, False]
    log = (await consultar(banco, select(AuditLog).where(AuditLog.acao == "ATUALIZAR_CONGELACAO")))[0]
    assert log.categoria == "NEGOCIO_CLINICO"
    assert log.usuario == USUARIO
    assert json.loads(log.dados_anteriores)["laudo_texto"] is None
    assert json.loads(log.dados_novos)["laudo_texto"] == DADOS_COMPLETOS["laudo_texto"]


async def test_quantidade_de_laminas_invalida_e_recusada(api):
    exame_id = await receber_co(api)

    resposta = await api.put(f"{BASE}/exames/{exame_id}", json={"qtde_laminas": 0})

    assert resposta.status_code in (400, 422)


async def test_marcar_laudo_registrado_grava_quem_e_quando(api, banco):
    exame_id = await receber_co(api)
    await api.put(f"{BASE}/exames/{exame_id}", json={"laudo_texto": "Benigno."})

    resposta = await api.put(f"{BASE}/exames/{exame_id}/laudo-registrado-aghu", json={"registrado": True})

    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["laudo_copiado_aghu"] is True
    assert dados["laudo_copiado_por"] == USUARIO
    assert dados["laudo_copiado_em"] is not None
    assert "MARCAR_LAUDO_AGHU" in await acoes_de_auditoria(banco)


async def test_marcar_laudo_registrado_sem_laudo_e_recusado(api):
    exame_id = await receber_co(api)

    resposta = await api.put(f"{BASE}/exames/{exame_id}/laudo-registrado-aghu", json={"registrado": True})

    assert resposta.status_code == 422
    assert "laudo" in resposta.json()["detail"]


async def test_mudar_o_laudo_desfaz_a_marcacao_do_aghu(api):
    exame_id = await receber_co(api)
    await preencher_e_marcar(api, exame_id)

    resposta = await api.put(f"{BASE}/exames/{exame_id}", json={"laudo_texto": "Laudo corrigido."})

    dados = resposta.json()
    assert dados["laudo_copiado_aghu"] is False
    assert dados["laudo_copiado_por"] is None


# --- Conclusão ---
async def test_concluir_tira_da_fila_e_segue_para_o_arquivo(api, banco):
    exame_id = await receber_co(api)
    await preencher_e_marcar(api, exame_id)

    resposta = await api.post(f"{BASE}/exames/{exame_id}/conclusao")

    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["concluida"] is True
    assert dados["etapa_atual"] == "ARQUIVO"
    assert all(etapa["feita"] for etapa in dados["etapas"])
    assert (await api.get(f"{BASE}/fila")).json() == []
    gravado = (await consultar(banco, select(Exame).where(Exame.id == exame_id)))[0]
    assert gravado.etapa_atual == "ARQUIVO"
    assert "CONCLUIR_CONGELACAO" in await acoes_de_auditoria(banco)


async def test_concluir_sem_os_dados_obrigatorios_e_recusado(api):
    exame_id = await receber_co(api)

    resposta = await api.post(f"{BASE}/exames/{exame_id}/conclusao")

    assert resposta.status_code == 422
    detalhe = resposta.json()["detail"]
    for falta in ("residente", "patologista", "lâminas", "laudo", "AGHU"):
        assert falta in detalhe


async def test_concluir_sem_marcar_o_aghu_e_recusado(api):
    exame_id = await receber_co(api)
    await api.put(f"{BASE}/exames/{exame_id}", json=DADOS_COMPLETOS)

    resposta = await api.post(f"{BASE}/exames/{exame_id}/conclusao")

    assert resposta.status_code == 422
    assert "registrado no AGHU" in resposta.json()["detail"]


async def test_congelacao_concluida_nao_e_mais_editada(api):
    exame_id = await receber_co(api)
    await preencher_e_marcar(api, exame_id)
    await api.post(f"{BASE}/exames/{exame_id}/conclusao")

    editar = await api.put(f"{BASE}/exames/{exame_id}", json={"qtde_laminas": 3})
    desmarcar = await api.put(f"{BASE}/exames/{exame_id}/laudo-registrado-aghu", json={"registrado": False})
    concluir_de_novo = await api.post(f"{BASE}/exames/{exame_id}/conclusao")

    assert {editar.status_code, desmarcar.status_code, concluir_de_novo.status_code} == {409}
