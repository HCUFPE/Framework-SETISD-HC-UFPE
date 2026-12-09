"""Cadastro de máscaras de texto da macroscopia (M8, change add-macroscopy-text-masks)."""

from typing import Any

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ..helpers.audit_helper import registrar_auditoria
from ..helpers.mascara_helper import erros_marcacao
from ..providers.interfaces.mascara_provider_interface import MascaraProviderInterface
from .reception_controller import agora_iso, responsavel_autenticado


ETAPA_MASCARA = "MACROSCOPIA"


class MascaraController:
    """Máscaras por tipo de material; alterações auditadas como CONFIGURACAO, sem exclusão física."""

    def __init__(self, provider: MascaraProviderInterface, session: AsyncSession):
        self.provider = provider
        self.session = session

    async def listar(self, somente_ativas: bool) -> list[dict[str, Any]]:
        return await self.provider.listar(ETAPA_MASCARA, somente_ativas)

    async def _existente(self, mascara_id: int) -> dict[str, Any]:
        mascara = await self.provider.buscar(mascara_id)
        if mascara is None or mascara["etapa"] != ETAPA_MASCARA:
            raise HTTPException(status_code=404, detail="Máscara não encontrada.")
        return mascara

    async def _validar(self, entrada: dict[str, Any], mascara_id: int | None = None) -> dict[str, str]:
        campos = {chave: (entrada.get(chave) or "").strip() for chave in ("nome", "tipoMaterial", "texto")}
        faltando = [rotulo for chave, rotulo in (("nome", "o nome"), ("tipoMaterial", "o tipo de material"), ("texto", "o texto"))
                    if not campos[chave]]
        if faltando:
            raise HTTPException(status_code=422, detail=f"Informe {', '.join(faltando)} da máscara.")
        if erros := erros_marcacao(campos["texto"]):
            raise HTTPException(status_code=422, detail=" ".join(erros))
        chave = (campos["nome"].casefold(), campos["tipoMaterial"].casefold())
        for item in await self.provider.listar(ETAPA_MASCARA, somente_ativas=True):
            if item["id"] != mascara_id and (item["nome"].casefold(), item["tipoMaterial"].casefold()) == chave:
                raise HTTPException(status_code=409, detail=f"Já existe a máscara ativa “{item['nome']}” para {item['tipoMaterial']}.")
        return campos

    async def _auditar(self, usuario: dict[str, Any], ip: str | None, acao: str, mascara_id: int, anterior: Any, novo: Any) -> None:
        # Último passo: a auditoria grava e confirma a transação junto com a alteração.
        await registrar_auditoria(
            db=self.session, usuario=responsavel_autenticado(usuario)["login"], categoria="CONFIGURACAO",
            acao=acao, recurso=f"mascara_texto:{mascara_id}", dados_anteriores=anterior, dados_novos=novo, ip_origem=ip,
        )

    async def criar(self, entrada: dict[str, Any], usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        campos = await self._validar(entrada)
        mascara = await self.provider.criar({
            **campos, "etapa": ETAPA_MASCARA, "ativo": True,
            "atualizadoPor": responsavel_autenticado(usuario), "atualizadoEm": agora_iso(),
        })
        await self._auditar(usuario, ip, "MASCARA_CRIADA", mascara["id"], None, mascara)
        return mascara

    async def atualizar(self, mascara_id: int, entrada: dict[str, Any], usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        anterior = await self._existente(mascara_id)
        campos = await self._validar(entrada, mascara_id) if anterior["ativo"] else None
        if campos is None:
            raise HTTPException(status_code=409, detail="Reative a máscara antes de editá-la.")
        mascara = await self.provider.atualizar(mascara_id, {
            **campos, "atualizadoPor": responsavel_autenticado(usuario), "atualizadoEm": agora_iso(),
        })
        await self._auditar(usuario, ip, "MASCARA_ALTERADA", mascara_id, anterior, mascara)
        return mascara

    async def alterar_situacao(self, mascara_id: int, ativo: bool, usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        anterior = await self._existente(mascara_id)
        if anterior["ativo"] == ativo:
            return anterior
        if ativo:
            await self._validar(anterior, mascara_id)
        mascara = await self.provider.atualizar(mascara_id, {
            "ativo": ativo, "atualizadoPor": responsavel_autenticado(usuario), "atualizadoEm": agora_iso(),
        })
        await self._auditar(usuario, ip, "MASCARA_REATIVADA" if ativo else "MASCARA_DESATIVADA", mascara_id, anterior, mascara)
        return mascara
