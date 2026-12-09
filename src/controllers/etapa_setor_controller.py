"""Base das bancadas setoriais (Macroscopia, Processamento): fila, leitura do código e chegada.

Cada setor define a etapa (`ETAPA`), o nome exibido (`SETOR`) e o prefixo das ações de
auditoria; as regras de fila e de chegada são as mesmas (atas de 28/10 e 18/11).
"""

import re
from collections.abc import Awaitable, Callable
from typing import Any, Literal, TypeVar

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..helpers.aghu_barcode_helper import extrair_codigo_e_amostra, prefixo_literal_alternativo
from ..helpers.caso_etapa_helper import ler_retorno
from ..helpers.fluxo_helper import STATUS_CASO_POR_ETAPA
from ..helpers.item_material_helper import TENTATIVAS_CODIGO_UNICO
from ..providers.interfaces.caso_etapa_provider_interface import CasoEtapaProviderInterface
from ..providers.interfaces.reception_provider_interface import ReceptionProviderInterface
from .reception_controller import (
    ETAPAS,
    STATUS_CASO_BLOQUEADOS,
    _auditar,
    _evento_historico,
    agora_iso,
    normalizar_codigo,
    responsavel_autenticado,
)


# Casos que nunca aparecem na fila, mesmo com ocorrência ativa (ex.: devolvido em andamento).
STATUS_FORA_DA_FILA = {"DEVOLVIDO", "CANCELADO"}
SituacaoFila = Literal["PENDENTE", "EM_ANDAMENTO", "TODAS"]
# Código de item material: amostra (-F2), cassete (-C3) ou lâmina (-L4) do caso.
_SUFIXO_ITEM_MATERIAL = re.compile(r"^(?P<caso>.+?)-[FCL]\d+$")


def _item_fila(registro: dict[str, Any]) -> dict[str, Any]:
    """Resume caso, solicitação e ocorrência para a lista da bancada."""
    caso = registro["caso"]
    solicitacao = registro["solicitacao"]
    ocorrencia = registro["ocorrencia"]
    amostras = solicitacao.get("amostras") or []
    return {
        "numeroInterno": caso["numeroInterno"],
        "tipoExame": caso["tipoExame"],
        "status": caso["status"],
        "codigoSolicitacao": solicitacao.get("codigoSolicitacao"),
        "nomePaciente": solicitacao.get("nomePaciente"),
        "prontuario": solicitacao.get("prontuario"),
        "procedimento": caso.get("procedimento"),
        "materiais": [amostra.get("descricaoMaterial") for amostra in amostras if amostra.get("descricaoMaterial")],
        "quantidadeAmostras": caso.get("quantidade") or len(amostras),
        "urgente": bool(caso.get("urgente")),
        "dataSolicitacao": solicitacao.get("dataSolicitacao"),
        "dataEntradaSap": caso.get("dataEntradaSap"),
        "naEtapaDesde": caso.get("etapaAtualDesde") or caso.get("dataEntradaSap"),
        "situacao": ocorrencia["status"],
        "iniciadaEm": ocorrencia.get("iniciadaEm"),
        "responsavel": ocorrencia.get("responsavelInicio"),
        # Retorno técnico (revisão da peça) ou por erro (regularização após devolução), para o selo.
        "retorno": ler_retorno(ocorrencia.get("observacao")),
    }


def _ordem_fila(item: dict[str, Any]) -> tuple[bool, str, str]:
    """Urgentes primeiro; depois a solicitação mais antiga (pedido do SAP em 18/11)."""
    return (not item["urgente"], item["dataSolicitacao"] or "", item["numeroInterno"])


Resultado = TypeVar("Resultado")


class EtapaSetorController:
    """Fila e chegada de uma etapa; subclasses definem `ETAPA`, `SETOR`, `NO_SETOR` e `TIPOS_EXAME`."""

    ETAPA: str = ""
    SETOR: str = ""
    # Setor com preposição, para as mensagens: "na Macroscopia", "no Processamento".
    NO_SETOR: str = ""
    # Tipos de exame atendidos pela bancada; None aceita todos os que passam pela etapa.
    TIPOS_EXAME: frozenset[str] | None = None

    def __init__(self, casos: ReceptionProviderInterface, etapas: CasoEtapaProviderInterface, session: AsyncSession):
        self.casos = casos
        self.etapas = etapas
        self.session = session

    def _atende(self, tipo_exame: str) -> bool:
        return self.TIPOS_EXAME is None or tipo_exame in self.TIPOS_EXAME

    async def _com_codigo_unico(self, operacao: Callable[[], Awaitable[Resultado]]) -> Resultado:
        """Refaz a operação inteira quando outra gravação simultânea já usou o código calculado.

        Vale para cassetes e lâminas (HC5 RNF005): a colisão de chave aparece no `flush`, antes
        do commit da auditoria; o rollback descarta a tentativa, e a nova leitura calcula o
        próximo código livre. Mesmo padrão do vínculo de IHQ na Recepção.
        """
        for tentativa in range(TENTATIVAS_CODIGO_UNICO):
            try:
                return await operacao()
            except IntegrityError as erro:
                await self.session.rollback()
                if tentativa == TENTATIVAS_CODIGO_UNICO - 1:
                    raise HTTPException(
                        status_code=409,
                        detail="Outra gravação simultânea usou o mesmo código neste caso. Tente novamente.",
                    ) from erro
        raise AssertionError("As tentativas de gerar um código único terminaram sem resposta")

    async def listar_fila(self, situacao: SituacaoFila = "TODAS") -> list[dict[str, Any]]:
        """Lista os casos com ocorrência ativa na etapa, urgentes no topo."""
        registros = await self.etapas.listar_fila(self.ETAPA, STATUS_FORA_DA_FILA)
        itens = [_item_fila(registro) for registro in registros if self._atende(registro["caso"]["tipoExame"])]
        if situacao != "TODAS":
            itens = [item for item in itens if item["situacao"] == situacao]
        return sorted(itens, key=_ordem_fila)

    async def _caso_existente(self, numero: str) -> dict[str, Any]:
        caso = await self.casos.buscar_caso(normalizar_codigo(numero))
        if caso is None:
            raise HTTPException(status_code=404, detail=f"Caso {normalizar_codigo(numero)} não encontrado.")
        return caso

    async def _localizar_caso(self, codigo: str) -> dict[str, Any]:
        """Resolve número interno, código de item material ou etiqueta AGHU para um caso."""
        leitura = normalizar_codigo(codigo)
        if not leitura:
            raise HTTPException(status_code=422, detail="Informe o código lido ou o número interno.")
        sufixo = _SUFIXO_ITEM_MATERIAL.match(leitura)
        for numero in (leitura, sufixo.group("caso") if sufixo else None):
            if numero and (caso := await self.casos.buscar_caso(numero)):
                return caso

        codigo_solicitacao, _ = extrair_codigo_e_amostra(leitura)
        exames = await self.casos.listar_exames_da_solicitacao(codigo_solicitacao)
        alternativo = prefixo_literal_alternativo(leitura, codigo_solicitacao)
        if not exames and alternativo:
            exames = await self.casos.listar_exames_da_solicitacao(alternativo)
        candidatos: list[dict[str, Any]] = []
        for exame in exames:
            if exame.get("casoNumero") and (caso := await self.casos.buscar_caso(exame["casoNumero"])):
                candidatos.append(caso)
        if not candidatos:
            raise HTTPException(status_code=404, detail=f"Nenhum caso recebido encontrado para o código {leitura}.")
        # Uma solicitação pode ter HP e CG: prefere o caso que está nesta etapa.
        return next((caso for caso in candidatos if caso.get("etapaAtual") == self.ETAPA), candidatos[0])

    async def registrar_chegada(self, codigo: str, usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        """Assume o caso na bancada: PENDENTE → EM_ANDAMENTO, com histórico e auditoria."""
        caso = await self._localizar_caso(codigo)
        numero = caso["numeroInterno"]
        if caso["status"] in STATUS_CASO_BLOQUEADOS:
            rotulo = STATUS_CASO_BLOQUEADOS[caso["status"]]
            raise HTTPException(status_code=409, detail=f'O caso {numero} está "{rotulo}" e não pode ser assumido {self.NO_SETOR}.')
        ocorrencia = await self.etapas.buscar_ocorrencia_ativa(numero, self.ETAPA)
        if ocorrencia is None:
            etapa_atual = ETAPAS.get(caso.get("etapaAtual") or "", "nenhuma")
            raise HTTPException(status_code=409, detail=f"O caso {numero} não está {self.NO_SETOR} (etapa atual: {etapa_atual}).")
        if not self._atende(caso["tipoExame"]):
            raise HTTPException(
                status_code=409,
                detail=f"Exames {caso['tipoExame']} ainda não são atendidos {self.NO_SETOR} neste sistema.",
            )

        responsavel = responsavel_autenticado(usuario)
        if ocorrencia["status"] == "PENDENTE":
            iniciada = await self.etapas.iniciar_ocorrencia(ocorrencia["id"], responsavel, agora_iso())
            if iniciada is not None:
                return await self._confirmar_chegada(caso, ocorrencia, iniciada, usuario, ip)
            # Outra chegada venceu a corrida: segue como "já em andamento".
            ocorrencia = await self.etapas.buscar_ocorrencia_ativa(numero, self.ETAPA) or ocorrencia

        # Chegada repetida (ou de outra pessoa): não bloqueia nem duplica evento (ata de 28/10).
        return {
            "registrada": False,
            "ocorrencia": ocorrencia,
            "assumidoPor": ocorrencia.get("responsavelInicio"),
            "caso": caso,
        }

    async def _confirmar_chegada(
        self,
        caso: dict[str, Any],
        anterior: dict[str, Any],
        ocorrencia: dict[str, Any],
        usuario: dict[str, Any],
        ip: str | None,
    ) -> dict[str, Any]:
        """Atualiza o cache do caso, o histórico e a auditoria na mesma transação."""
        numero = caso["numeroInterno"]
        responsavel = responsavel_autenticado(usuario)
        status_anterior = caso["status"]
        caso["status"] = STATUS_CASO_POR_ETAPA[self.ETAPA]
        await self.casos.salvar_caso(caso)
        await self.casos.adicionar_historico(numero, _evento_historico(
            responsavel, "ETAPA_RECEBIDA", f"Recebido {self.NO_SETOR}",
            f"Material assumido na bancada por {responsavel['nome']}.",
            setor=self.SETOR, ocorrido_em=ocorrencia["iniciadaEm"],
        ))
        await _auditar(
            self.session, usuario, ip, f"{self.ETAPA}_CHEGADA", f"caso_ap:{numero}",
            {"status": status_anterior, "ocorrencia": anterior},
            {"status": caso["status"], "ocorrencia": ocorrencia},
        )
        return {
            "registrada": True,
            "ocorrencia": ocorrencia,
            "assumidoPor": responsavel,
            "caso": await self.casos.buscar_caso(numero) or caso,
        }
