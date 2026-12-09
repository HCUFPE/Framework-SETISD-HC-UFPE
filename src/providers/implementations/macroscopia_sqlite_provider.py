"""Provider SQLAlchemy assíncrono dos registros de macroscopia e dos cassetes da clivagem."""

import json
import re
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ...helpers.item_material_helper import PREFIXO_CASSETE, proximo_codigo
from ...helpers.laudo_macroscopia_helper import registro_legado
from ...models.ap_caso_etapa import ApCasoEtapa
from ...models.ap_reception import ApCaso, ApItemMaterial, ApSolicitacao
from ...models.ap_registro_diagnostico import ApRegistroDiagnostico
from ...models.ap_registro_macroscopia import ApRegistroMacroscopia
from ..interfaces.macroscopia_provider_interface import MacroscopiaProviderInterface


# Campos editáveis: nome camelCase da API → coluna.
_CAMPOS = {
    "situacao": "situacao",
    "tipoMaterial": "tipo_material",
    "descricoesAmostras": "descricoes_amostras",
    "descricaoMacroscopica": "descricao_macroscopica",
    "sobraEmFixador": "sobra_em_fixador",
    "pesoGramas": "peso_gramas",
    "medidas": "medidas",
    "rotaProcessamento": "rota_processamento",
    "responsavel": "responsavel",
    "atualizadoEm": "atualizado_em",
    "registradoEm": "registrado_em",
}
_JSON = {"descricoes_amostras", "responsavel"}


def _colunas(dados: dict[str, Any]) -> dict[str, Any]:
    """Converte o dicionário da API em valores de coluna, serializando os campos JSON."""
    valores: dict[str, Any] = {}
    for chave, coluna in _CAMPOS.items():
        if chave in dados:
            valor = dados[chave]
            valores[coluna] = json.dumps(valor, ensure_ascii=False) if coluna in _JSON else valor
    return valores


# Blocos anteriores ao M5 (carga de demonstração da Recepção) usam rótulos como "Bloco A".
_ROTULO_BLOCO_LEGADO = re.compile(r"^BLOCO\s+(?P<rotulo>[A-Z]+\d*)$", re.IGNORECASE)


def _cassete(item: ApItemMaterial) -> dict[str, Any]:
    """Item `BLOCO` no formato da bancada: código, amostra de origem e campos da clivagem.

    Blocos gravados antes da clivagem do M5 não têm fragmentos nem colorações; os campos
    recebem valores neutros para que as bancadas não quebrem ao exibi-los.
    """
    dados = json.loads(item.payload)
    legado = _ROTULO_BLOCO_LEGADO.match(str(dados.get("rotulo") or ""))
    if legado:
        dados["rotulo"] = legado.group("rotulo").upper()
    dados.setdefault("quantidadeFragmentos", None)
    dados.setdefault("fragmentosVarios", False)
    dados.setdefault("descricao", None)
    dados.setdefault("coloracoesEspeciais", [])
    dados.setdefault("ocorrenciaMacroscopiaId", None)
    return {**dados, "codigo": item.codigo, "codigoAmostra": item.codigo_pai}


def _payload(registro: ApRegistroMacroscopia) -> dict[str, Any]:
    """Converte a linha no formato camelCase consumido pelo Vue."""
    return {
        "id": registro.id,
        "casoNumero": registro.caso_numero,
        "casoEtapaId": registro.caso_etapa_id,
        "situacao": registro.situacao,
        "versao": registro.versao,
        "tipoMaterial": registro.tipo_material,
        "descricoesAmostras": json.loads(registro.descricoes_amostras or "[]"),
        "descricaoMacroscopica": registro.descricao_macroscopica,
        "sobraEmFixador": registro.sobra_em_fixador,
        "pesoGramas": registro.peso_gramas,
        "medidas": registro.medidas,
        "rotaProcessamento": registro.rota_processamento,
        "responsavel": json.loads(registro.responsavel),
        "criadoEm": registro.criado_em,
        "atualizadoEm": registro.atualizado_em,
        "registradoEm": registro.registrado_em,
    }


TIPO_LAUDO = "LAUDO_MACROSCOPICO"


def _laudo(versao: ApRegistroDiagnostico) -> dict[str, Any]:
    return {
        "id": versao.id,
        "casoNumero": versao.caso_numero,
        "tipo": versao.tipo,
        "casoEtapaId": versao.caso_etapa_id,
        "registroMacroscopiaId": versao.registro_macroscopia_id,
        "versao": versao.versao,
        "versaoAnteriorId": versao.versao_anterior_id,
        "texto": versao.texto,
        "autor": json.loads(versao.autor),
        "registradoEm": versao.registrado_em,
        "motivoCorrecao": versao.motivo_correcao,
        "status": versao.status,
    }


class MacroscopiaSqliteProvider(MacroscopiaProviderInterface):
    """Persistência APP_DB; participa da transação aberta pelo controller."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def buscar_por_ocorrencia(self, caso_etapa_id: int) -> dict[str, Any] | None:
        resultado = await self.session.execute(
            select(ApRegistroMacroscopia).where(ApRegistroMacroscopia.caso_etapa_id == caso_etapa_id)
        )
        registro = resultado.scalar_one_or_none()
        return _payload(registro) if registro else None

    async def buscar_ultimo_concluido(self, caso_numero: str) -> dict[str, Any] | None:
        concluidos = await self.listar_concluidos(caso_numero)
        return concluidos[-1] if concluidos else None

    async def listar_concluidos(self, caso_numero: str) -> list[dict[str, Any]]:
        resultado = await self.session.execute(
            select(ApRegistroMacroscopia)
            .where(ApRegistroMacroscopia.caso_numero == caso_numero, ApRegistroMacroscopia.situacao == "CONCLUIDO")
            .order_by(ApRegistroMacroscopia.id.asc())
        )
        return [_payload(registro) for registro in resultado.scalars().all()]

    async def criar(self, caso_numero: str, caso_etapa_id: int, dados: dict[str, Any]) -> dict[str, Any]:
        registro = ApRegistroMacroscopia(
            caso_numero=caso_numero,
            caso_etapa_id=caso_etapa_id,
            versao=1,
            criado_em=dados["atualizadoEm"],
            **_colunas(dados),
        )
        self.session.add(registro)
        await self.session.flush()
        return _payload(registro)

    async def atualizar(self, registro_id: int, versao_lida: int, dados: dict[str, Any]) -> dict[str, Any] | None:
        resultado = await self.session.execute(
            update(ApRegistroMacroscopia)
            .where(
                ApRegistroMacroscopia.id == registro_id,
                ApRegistroMacroscopia.versao == versao_lida,
                ApRegistroMacroscopia.situacao == "RASCUNHO",
            )
            .values(versao=versao_lida + 1, **_colunas(dados))
        )
        if resultado.rowcount != 1:
            return None
        registro = await self.session.get(ApRegistroMacroscopia, registro_id)
        await self.session.refresh(registro)
        return _payload(registro)

    async def _blocos(self, caso_numero: str) -> list[ApItemMaterial]:
        resultado = await self.session.execute(
            select(ApItemMaterial).where(ApItemMaterial.caso_numero == caso_numero).order_by(ApItemMaterial.codigo)
        )
        return [item for item in resultado.scalars().all() if json.loads(item.payload).get("tipoItem") == "BLOCO"]

    async def listar_cassetes(self, caso_numero: str) -> list[dict[str, Any]]:
        cassetes = [_cassete(item) for item in await self._blocos(caso_numero)]
        ativos = [item for item in cassetes if not item.get("removidoEm")]
        return sorted(ativos, key=lambda item: (item["criadoEm"], item["codigo"]))

    async def proximo_codigo_cassete(self, caso_numero: str) -> str:
        # Opaco e sem dado pessoal (04-modelo-dados.md); nunca reaproveita o de um cassete removido.
        return proximo_codigo(caso_numero, PREFIXO_CASSETE, [item.codigo for item in await self._blocos(caso_numero)])

    async def criar_cassete(
        self, caso_numero: str, codigo: str, codigo_amostra: str, dados: dict[str, Any]
    ) -> dict[str, Any]:
        item = ApItemMaterial(
            codigo=codigo, caso_numero=caso_numero, codigo_pai=codigo_amostra,
            payload=json.dumps(dados, ensure_ascii=False),
        )
        self.session.add(item)
        await self.session.flush()
        return _cassete(item)

    async def atualizar_cassete(self, codigo: str, dados: dict[str, Any]) -> dict[str, Any]:
        item = await self.session.get(ApItemMaterial, codigo)
        item.payload = json.dumps(dados, ensure_ascii=False)
        await self.session.flush()
        return _cassete(item)

    async def listar_laudos(self, caso_numero: str) -> list[dict[str, Any]]:
        resultado = await self.session.execute(
            select(ApRegistroDiagnostico)
            .where(ApRegistroDiagnostico.caso_numero == caso_numero, ApRegistroDiagnostico.tipo == TIPO_LAUDO)
            .order_by(ApRegistroDiagnostico.versao.asc())
        )
        return [_laudo(item) for item in resultado.scalars().all()]

    async def registrar_versao_laudo(
        self, caso_numero: str, dados: dict[str, Any], substituir_id: int | None = None
    ) -> dict[str, Any] | None:
        numero_versao = 1
        if substituir_id is not None:
            resultado = await self.session.execute(
                update(ApRegistroDiagnostico)
                .where(ApRegistroDiagnostico.id == substituir_id, ApRegistroDiagnostico.status == "CONCLUIDO")
                .values(status="SUBSTITUIDO")
            )
            if resultado.rowcount != 1:
                return None
            anterior = await self.session.get(ApRegistroDiagnostico, substituir_id)
            numero_versao = anterior.versao + 1
        versao = ApRegistroDiagnostico(
            caso_numero=caso_numero,
            tipo=TIPO_LAUDO,
            caso_etapa_id=dados.get("casoEtapaId"),
            registro_macroscopia_id=dados.get("registroMacroscopiaId"),
            versao=numero_versao,
            versao_anterior_id=substituir_id,
            texto=dados["texto"],
            autor=json.dumps(dados["autor"], ensure_ascii=False),
            registrado_em=dados["registradoEm"],
            motivo_correcao=dados.get("motivoCorrecao"),
            status="CONCLUIDO",
        )
        self.session.add(versao)
        await self.session.flush()
        return _laudo(versao)

    async def sincronizar_laudos_legados(self) -> int:
        com_laudo = select(ApRegistroDiagnostico.registro_macroscopia_id).where(
            ApRegistroDiagnostico.registro_macroscopia_id.is_not(None)
        )
        resultado = await self.session.execute(
            select(ApRegistroMacroscopia)
            .where(ApRegistroMacroscopia.situacao == "CONCLUIDO", ApRegistroMacroscopia.id.not_in(com_laudo))
            .order_by(ApRegistroMacroscopia.id.asc())
        )
        criados = 0
        for registro in resultado.scalars().all():
            vigente = next((item for item in await self.listar_laudos(registro.caso_numero) if item["status"] == "CONCLUIDO"), None)
            await self.registrar_versao_laudo(registro.caso_numero, {
                "casoEtapaId": registro.caso_etapa_id,
                "registroMacroscopiaId": registro.id,
                "texto": registro.descricao_macroscopica or "",
                "autor": json.loads(registro.responsavel),
                "registradoEm": registro.registrado_em or registro.atualizado_em,
                "motivoCorrecao": "Nova macroscopia" if vigente else None,
            }, vigente["id"] if vigente else None)
            criados += 1
        return criados

    async def _amostras_legadas(self, caso: ApCaso) -> list[dict[str, Any]]:
        """Amostras-raiz do caso com número e descrição AGHU, como na bancada.

        Sem retrato de cassetes: os blocos legados não têm fragmentos registrados, e o resumo da
        clivagem informaria uma contagem que não existe; o texto legado já cita os cassetes.
        """
        solicitacao = await self.session.get(ApSolicitacao, caso.solicitacao_id) if caso.solicitacao_id else None
        amostras_aghu = (json.loads(solicitacao.payload).get("amostras") or []) if solicitacao else []
        itens = (await self.session.execute(
            select(ApItemMaterial).where(ApItemMaterial.caso_numero == caso.numero_interno).order_by(ApItemMaterial.codigo)
        )).scalars().all()
        raizes = [(item, json.loads(item.payload)) for item in itens]
        raizes = [(item, dados) for item, dados in raizes if dados.get("tipoItem", "AMOSTRA") == "AMOSTRA"]
        amostras = []
        for indice, (item, dados) in enumerate(raizes):
            posicional = amostras_aghu[indice] if indice < len(amostras_aghu) else {}
            numero = str(dados.get("numeroAmostraAghu") or posicional.get("numeroAmostra") or indice + 1)
            aghu = next((a for a in amostras_aghu if str(a.get("numeroAmostra")) == numero), posicional)
            amostras.append({
                "codigoAmostra": item.codigo,
                "numeroAmostra": numero,
                "descricaoMaterial": aghu.get("descricaoMaterial") or "",
            })
        return amostras

    async def sincronizar_macroscopias_legadas(self) -> int:
        """Bancos de desenvolvimento: converte a macro da carga de demonstração em registro concluído.

        Só casos HP com ocorrência de Macroscopia concluída e sem nenhum registro próprio. A
        entrada `MACROSCOPIA` sai do payload do caso, porque o detalhe passa a exibi-la a partir
        do registro (evita a mesma descrição duas vezes). Idempotente.
        """
        com_registro = select(ApRegistroMacroscopia.caso_numero)
        casos = (await self.session.execute(
            select(ApCaso).where(ApCaso.tipo_exame == "HP", ApCaso.numero_interno.not_in(com_registro))
        )).scalars().all()
        criados = 0
        for caso in casos:
            payload = json.loads(caso.payload)
            legado = next((item for item in payload.get("registros") or [] if item.get("etapa") == "MACROSCOPIA"), None)
            ocorrencia = (await self.session.execute(
                select(ApCasoEtapa)
                .where(ApCasoEtapa.caso_numero == caso.numero_interno, ApCasoEtapa.etapa == "MACROSCOPIA", ApCasoEtapa.status == "CONCLUIDA")
                .order_by(ApCasoEtapa.sequencia.desc())
            )).scalars().first()
            if legado is None or ocorrencia is None:
                continue
            dados = registro_legado(caso.numero_interno, legado, await self._amostras_legadas(caso))
            dados["atualizadoEm"] = dados["registradoEm"] or ocorrencia.concluida_em or ocorrencia.criado_em
            dados["registradoEm"] = dados["registradoEm"] or dados["atualizadoEm"]
            await self.criar(caso.numero_interno, ocorrencia.id, dados)
            payload["registros"] = [item for item in payload["registros"] if item is not legado]
            caso.payload = json.dumps(payload, ensure_ascii=False)
            criados += 1
        await self.session.flush()
        return criados
