"""Testes da fila do Arquivo: exames que chegaram à etapa Arquivo e a confirmação de chegada."""
import pytest

from tests.test_congelacao import DADOS_COMPLETOS, receber_co
from tests.test_recebimento import (  # noqa: F401 (fixtures usadas pelos testes)
    anonimo,
    api,
    banco,
    csv_de_exemplo,
    relogio_fixo,
)

pytestmark = pytest.mark.asyncio

FILA = "/api/fluxo/filas/arquivo"


async def concluir_co(api) -> int:
    """Recebe e conclui uma congelação, que segue para o Arquivo."""
    exame_id = await receber_co(api)
    assert (await api.put(f"/api/congelacao/exames/{exame_id}", json=DADOS_COMPLETOS)).status_code == 200
    marcado = await api.put(f"/api/congelacao/exames/{exame_id}/laudo-registrado-aghu", json={"registrado": True})
    assert marcado.status_code == 200, marcado.text
    concluido = await api.post(f"/api/congelacao/exames/{exame_id}/conclusao")
    assert concluido.status_code == 200, concluido.text
    return exame_id


async def test_co_concluido_chega_a_receber_e_entra_na_fila_ao_confirmar(api):
    exame_id = await concluir_co(api)

    fila = (await api.get(FILA)).json()
    assert [item["id"] for item in fila["a_receber"]] == [str(exame_id)]
    assert fila["a_receber"][0]["deOnde"] == "Congelação"
    assert fila["fila"] == []
    assert next(aba for aba in fila["abas"] if aba["key"] == "arquivo")["count"] == 1

    chegada = await api.post(f"{FILA}/confirmar-chegada/{exame_id}")
    assert chegada.status_code == 200, chegada.text

    fila = (await api.get(FILA)).json()
    assert fila["a_receber"] == []
    assert [item["id"] for item in fila["fila"]] == [str(exame_id)]


async def test_exame_fora_do_arquivo_nao_tem_chegada_confirmada(api):
    exame_id = await receber_co(api)
    resposta = await api.post(f"{FILA}/confirmar-chegada/{exame_id}")
    assert resposta.status_code == 409
    assert (await api.get(FILA)).json()["a_receber"] == []
