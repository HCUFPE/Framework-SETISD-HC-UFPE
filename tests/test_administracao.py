"""Testes da Administração: usuários e perfis (RF002) e escala de plantão da congelação."""
import json

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from src.auth.auth import auth_handler
from src.main import app
from src.models.audit_log import AuditLog
from src.models.usuario import UsuarioPerfil
from tests.test_recebimento import anonimo, api, banco, consultar  # noqa: F401 (fixtures)

pytestmark = pytest.mark.asyncio

BASE = "/api/administracao"
ADMIN = "admin.teste"


@pytest_asyncio.fixture
async def admin(banco):
    """Cliente autenticado como administrador (grupo do AD)."""
    token = auth_handler.create_access_token({"username": ADMIN, "groups": ["GLO-SEC-HCPE-SETISD"]})
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://teste",
        headers={"Authorization": f"Bearer {token}"},
    ) as cliente:
        yield cliente


async def adicionar(cliente, login: str, perfil: str = "RESIDENTE"):
    """Cadastra o usuário com o perfil."""
    return await cliente.post(f"{BASE}/usuarios", json={"login": login, "perfil": perfil})


async def test_gestao_de_usuarios_exige_administrador(anonimo, api):
    assert (await anonimo.get(f"{BASE}/usuarios")).status_code == 401
    resposta = await api.get(f"{BASE}/usuarios")
    assert resposta.status_code == 403
    assert resposta.json() == {"detail": "Sem permissão para este setor"}


async def test_busca_no_ad_por_nome(admin):
    await adicionar(admin, "igor.matos")
    resposta = await admin.get(f"{BASE}/ad/usuarios", params={"nome": "dr."})
    assert resposta.status_code == 200
    por_login = {item["login"]: item for item in resposta.json()}
    assert por_login["igor.matos"]["ja_cadastrado"] is True
    assert por_login["renato.lins"]["ja_cadastrado"] is False
    assert (await admin.get(f"{BASE}/ad/usuarios", params={"nome": "ab"})).status_code == 400


async def test_adicionar_usuario_usa_os_dados_do_ad_e_audita(admin, banco):
    resposta = await adicionar(admin, "julia.prado")
    assert resposta.status_code == 201, resposta.text
    criado = resposta.json()
    assert criado["nome"] == "Dra. Júlia Prado"
    assert criado["perfil"] == "RESIDENTE" and criado["perfil_rotulo"] == "Residente"
    assert criado["ativo"] is True

    log = (await consultar(banco, select(AuditLog).where(AuditLog.acao == "CRIAR_USUARIO")))[0]
    assert log.categoria == "SEGURANCA" and log.recurso == "usuario:julia.prado"
    assert log.usuario == ADMIN and log.ip_origem
    assert json.loads(log.dados_novos)["perfil"] == "RESIDENTE"

    assert (await adicionar(admin, "julia.prado")).status_code == 409
    assert (await adicionar(admin, "naoexiste")).status_code == 404
    assert (await adicionar(admin, "bruno.alves", "CHEFE")).json() == {"detail": "Perfil inválido."}


async def test_alterar_perfil_guarda_historico_e_audita(admin, banco):
    await adicionar(admin, "bruno.alves", "TECNICO")
    resposta = await admin.put(f"{BASE}/usuarios/bruno.alves/perfil", json={"perfil": "MACROSCOPISTA"})
    assert resposta.status_code == 200
    assert resposta.json()["perfil_rotulo"] == "Macroscopista"

    perfis = await consultar(banco, select(UsuarioPerfil).order_by(UsuarioPerfil.id))
    assert [(p.perfil, p.ativo) for p in perfis] == [("TECNICO", False), ("MACROSCOPISTA", True)]
    log = (await consultar(banco, select(AuditLog).where(AuditLog.acao == "ALTERAR_PERFIL_USUARIO")))[0]
    assert json.loads(log.dados_anteriores) == {"perfil": "TECNICO"}
    assert json.loads(log.dados_novos) == {"perfil": "MACROSCOPISTA"}


async def test_usuario_inativo_nao_entra_e_ativo_leva_o_perfil_local(admin, anonimo):
    await adicionar(admin, "residente", "RESIDENTE")
    assert (await admin.put(f"{BASE}/usuarios/residente/situacao", json={"ativo": False})).json()["ativo"] is False

    negado = await anonimo.post("/api/login", data={"username": "residente", "password": "admin"})
    assert negado.status_code == 403
    assert "inativo" in negado.json()["detail"]

    await admin.put(f"{BASE}/usuarios/residente/situacao", json={"ativo": True})
    aceito = await anonimo.post("/api/login", data={"username": "residente", "password": "admin"})
    assert aceito.status_code == 200
    payload = auth_handler.decode_token(aceito.json()["access_token"])
    assert payload["perfil_local"] == "RESIDENTE"


async def test_administrador_nao_inativa_a_si_mesmo(admin):
    await adicionar(admin, ADMIN.replace(".teste", ".silva"))  # garante cadastro de outro
    resposta = await admin.put(f"{BASE}/usuarios/{ADMIN}/situacao", json={"ativo": False})
    assert resposta.status_code == 404  # não cadastrado
    # Cadastrado (mock aceita login com ponto) e tentando se inativar:
    await adicionar(admin, ADMIN, "ADMIN_SETOR")
    proprio = await admin.put(f"{BASE}/usuarios/{ADMIN}/situacao", json={"ativo": False})
    assert proprio.status_code == 400


async def test_escala_so_aceita_residente_ativo_e_audita(admin, api, banco):
    await adicionar(admin, "julia.prado", "RESIDENTE")
    await adicionar(admin, "renato.lins", "PATOLOGISTA")

    recusada = await admin.put(
        f"{BASE}/escala-plantao", json={"dias": [{"dia": "2026-12-08", "residente_login": "renato.lins"}]}
    )
    assert recusada.status_code == 400

    salva = await admin.put(
        f"{BASE}/escala-plantao", json={"dias": [{"dia": "2026-12-08", "residente_login": "julia.prado"}]}
    )
    assert salva.status_code == 200, salva.text
    assert salva.json()["alterados"] == 1

    # Leitura liberada para todos os perfis.
    escala = (await api.get(f"{BASE}/escala-plantao", params={"inicio": "2026-12-07", "dias": 7})).json()
    terca = next(dia for dia in escala["dias"] if dia["dia"] == "2026-12-08")
    assert terca["rotulo"] == "Ter 08/12"
    assert terca["residente_nome"] == "Dra. Júlia Prado"

    log = (await consultar(banco, select(AuditLog).where(AuditLog.acao == "ALTERAR_ESCALA_PLANTAO_CONGELACAO")))[0]
    assert log.categoria == "CONFIGURACAO"
    assert json.loads(log.dados_anteriores) == {"2026-12-08": None}
    assert json.loads(log.dados_novos) == {"2026-12-08": "julia.prado"}

    # Usuário comum não edita.
    assert (await api.put(f"{BASE}/escala-plantao", json={"dias": [{"dia": "2026-12-09"}]})).status_code == 403
