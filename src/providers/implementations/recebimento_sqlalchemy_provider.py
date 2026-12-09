import asyncio
from datetime import datetime
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple, TypeVar

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from ...models.exame import (
    Amostra,
    BancadaLaboratorio,
    ConferenciaAmostra,
    Congelacao,
    ETAPA_RECEPCAO,
    Exame,
    Impressao,
    MotivoNaoConformidade,
    NaoConformidade,
    ProcedimentoHp,
    SequenciaNumeroInterno,
    SiglaExame,
    SITUACAO_NC_AGUARDANDO,
    SITUACAO_NC_RECEBIDA_DEPOIS,
    StatusItemAghu,
    formatar_numero_interno,
)
from ..interfaces.recebimento_provider_interface import RecebimentoProviderInterface

MAX_TENTATIVAS = 5
ESPERA_ENTRE_TENTATIVAS_SEGUNDOS = 0.2

T = TypeVar("T")


def _exame_para_dict(exame: Exame) -> Dict[str, Any]:
    """Converte um exame em dicionário, sem as amostras."""
    return {
        "id": exame.id,
        "numero_interno": exame.numero_interno,
        "tipo": exame.tipo,
        "codigo_solicitacao": exame.codigo_solicitacao,
        "prontuario": exame.prontuario,
        "origem": exame.origem,
        "especialidade": exame.especialidade,
        "unidade": exame.unidade,
        "etapa_atual": exame.etapa_atual,
        "urgente": exame.urgente,
        "quantidade_pecas": exame.quantidade_pecas,
        "procedimento_id": exame.procedimento_id,
        "exame_origem_id": exame.exame_origem_id,
        "referencia_hp": exame.referencia_hp,
        "externo": bool(exame.externo),
        "caminho_externo": exame.caminho_externo,
        "etapa_inicial": exame.etapa_inicial,
        "etapas_realizadas_fora": list(exame.etapas_realizadas_fora or []),
        "referencia_externa": exame.referencia_externa,
        "numero_cmce": exame.numero_cmce,
        "recebido_por": exame.recebido_por,
        "recebido_em": exame.recebido_em,
    }


def _amostra_para_dict(amostra: Amostra) -> Dict[str, Any]:
    """Converte uma amostra em dicionário."""
    return {
        "id": amostra.id,
        "numero_amostra": amostra.numero_amostra,
        "bancada": amostra.bancada,
        "sigla_exame": amostra.sigla_exame,
        "nome_exame": amostra.nome_exame,
        "descricao_material": amostra.descricao_material,
        "descricao_informada": amostra.descricao_informada,
        "cod_status_item": amostra.cod_status_item,
    }


def _nao_conformidade_para_dict(registro: NaoConformidade, motivo: str) -> Dict[str, Any]:
    """Converte uma não conformidade em dicionário, com a descrição do motivo."""
    return {
        "id": registro.id,
        "codigo_solicitacao": registro.codigo_solicitacao,
        "identificacao_material": registro.identificacao_material,
        "tipo_exame": registro.tipo_exame,
        "exame_id": registro.exame_id,
        "momento": registro.momento,
        "acao": registro.acao,
        "motivo_id": registro.motivo_id,
        "motivo": motivo,
        "detalhamento": registro.detalhamento,
        "numero_cmce": registro.numero_cmce,
        "medico_solicitante": registro.medico_solicitante,
        "situacao": registro.situacao,
        "resolvida_por": registro.resolvida_por,
        "resolvida_em": registro.resolvida_em,
        "registrado_por": registro.registrado_por,
        "registrado_em": registro.registrado_em,
    }


def _motivo_para_dict(motivo: MotivoNaoConformidade) -> Dict[str, Any]:
    """Converte um motivo em dicionário."""
    return {
        "id": motivo.id,
        "descricao": motivo.descricao,
        "exige_detalhamento": motivo.exige_detalhamento,
    }


class RecebimentoSqlalchemyProvider(RecebimentoProviderInterface):
    """Persistência do recebimento no banco local da aplicação, via ORM."""

    def __init__(self, session: AsyncSession) -> None:
        """Guarda a sessão do banco local."""
        self.session = session

    async def listar_bancadas(self) -> Dict[str, Dict[str, str]]:
        """Retorna tipo (`bancada`) e prefixo dos laboratórios ativos, por `codigo_lab`."""
        resultado = await self.session.execute(
            select(BancadaLaboratorio).where(
                BancadaLaboratorio.ativo.is_(True), BancadaLaboratorio.deleted_at.is_(None)
            )
        )
        return {
            linha.codigo_lab: {"bancada": linha.bancada, "prefixo": linha.prefixo}
            for linha in resultado.scalars()
        }

    async def listar_status_item(self) -> Dict[str, Dict[str, Any]]:
        """Retorna os status de item configurados, por código."""
        resultado = await self.session.execute(
            select(StatusItemAghu).where(StatusItemAghu.deleted_at.is_(None))
        )
        return {
            linha.codigo: {
                "descricao": linha.descricao,
                "permite_recebimento": linha.permite_recebimento,
            }
            for linha in resultado.scalars()
        }

    async def listar_siglas(self) -> Dict[str, Dict[str, Any]]:
        """Retorna as siglas ativas, por sigla."""
        resultado = await self.session.execute(
            select(SiglaExame).where(SiglaExame.ativo.is_(True), SiglaExame.deleted_at.is_(None))
        )
        return {
            linha.sigla: {
                "codigo_lab": linha.codigo_lab,
                "procedimento_id": linha.procedimento_id,
                "exige_descricao": linha.exige_descricao,
                "prefixo": linha.prefixo,
            }
            for linha in resultado.scalars()
        }

    async def listar_procedimentos_hp(self) -> List[Dict[str, Any]]:
        """Retorna os procedimentos de HP ativos."""
        resultado = await self.session.execute(
            select(ProcedimentoHp)
            .where(ProcedimentoHp.ativo.is_(True), ProcedimentoHp.deleted_at.is_(None))
            .order_by(ProcedimentoHp.id)
        )
        return [{"id": linha.id, "descricao": linha.descricao} for linha in resultado.scalars()]

    async def obter_procedimento_hp(self, procedimento_id: int) -> Optional[Dict[str, Any]]:
        """Retorna um procedimento ativo pelo id, ou None se ele não existir ou estiver inativo."""
        resultado = await self.session.execute(
            select(ProcedimentoHp).where(
                ProcedimentoHp.id == procedimento_id,
                ProcedimentoHp.ativo.is_(True),
                ProcedimentoHp.deleted_at.is_(None),
            )
        )
        linha = resultado.scalar_one_or_none()
        return {"id": linha.id, "descricao": linha.descricao} if linha else None

    async def listar_motivos(self) -> List[Dict[str, Any]]:
        """Retorna os motivos de não conformidade ativos."""
        resultado = await self.session.execute(
            select(MotivoNaoConformidade)
            .where(MotivoNaoConformidade.ativo.is_(True), MotivoNaoConformidade.deleted_at.is_(None))
            .order_by(MotivoNaoConformidade.id)
        )
        return [_motivo_para_dict(motivo) for motivo in resultado.scalars()]

    async def obter_motivo(self, motivo_id: int) -> Optional[Dict[str, Any]]:
        """Retorna um motivo ativo pelo id, ou None se ele não existir ou estiver inativo."""
        resultado = await self.session.execute(
            select(MotivoNaoConformidade).where(
                MotivoNaoConformidade.id == motivo_id,
                MotivoNaoConformidade.ativo.is_(True),
                MotivoNaoConformidade.deleted_at.is_(None),
            )
        )
        motivo = resultado.scalar_one_or_none()
        return _motivo_para_dict(motivo) if motivo else None

    async def listar_exames_da_solicitacao(self, codigo_solicitacao: str) -> List[Dict[str, Any]]:
        """Retorna os exames recebidos da solicitação, do mais antigo ao mais recente."""
        return await self.listar_exames_das_solicitacoes([codigo_solicitacao])

    async def _amostras_dos_exames(self, ids: List[int]) -> Dict[int, List[Dict[str, Any]]]:
        """Retorna as amostras de cada exame, com a conferência gravada."""
        amostras: Dict[int, List[Dict[str, Any]]] = {}
        if not ids:
            return amostras
        resultado = await self.session.execute(
            select(Amostra, ConferenciaAmostra)
            .outerjoin(ConferenciaAmostra, ConferenciaAmostra.amostra_id == Amostra.id)
            .where(Amostra.exame_id.in_(ids), Amostra.deleted_at.is_(None))
            .order_by(Amostra.numero_amostra)
        )
        for amostra, conferencia in resultado.all():
            amostras.setdefault(amostra.exame_id, []).append(
                {
                    **_amostra_para_dict(amostra),
                    "conferencia": (
                        {
                            "conferido_por": conferencia.conferido_por,
                            "conferido_em": conferencia.conferido_em,
                        }
                        if conferencia
                        else None
                    ),
                }
            )
        return amostras

    async def listar_historico_da_solicitacao(self, codigo_solicitacao: str) -> List[Dict[str, Any]]:
        """Retorna os exames da solicitação com tudo o que foi gravado sobre eles."""
        origem = aliased(Exame)
        resultado = await self.session.execute(
            select(Exame, ProcedimentoHp.descricao, origem.numero_interno)
            .outerjoin(ProcedimentoHp, Exame.procedimento_id == ProcedimentoHp.id)
            .outerjoin(origem, Exame.exame_origem_id == origem.id)
            .where(Exame.codigo_solicitacao == codigo_solicitacao, Exame.deleted_at.is_(None))
            .order_by(Exame.id)
        )
        linhas = resultado.all()
        amostras = await self._amostras_dos_exames([exame.id for exame, _, _ in linhas])
        return [
            {
                **_exame_para_dict(exame),
                "procedimento": procedimento,
                "numero_exame_origem": numero_origem,
                "amostras": amostras.get(exame.id, []),
            }
            for exame, procedimento, numero_origem in linhas
        ]

    async def listar_nao_conformidades_da_solicitacao(
        self, codigo_solicitacao: str
    ) -> List[Dict[str, Any]]:
        """Retorna as não conformidades da solicitação, da mais antiga à mais recente."""
        resultado = await self.session.execute(
            select(NaoConformidade, MotivoNaoConformidade.descricao)
            .join(MotivoNaoConformidade, NaoConformidade.motivo_id == MotivoNaoConformidade.id)
            .where(
                NaoConformidade.codigo_solicitacao == codigo_solicitacao,
                NaoConformidade.deleted_at.is_(None),
            )
            .order_by(NaoConformidade.id)
        )
        return [_nao_conformidade_para_dict(registro, motivo) for registro, motivo in resultado.all()]

    async def listar_exames_das_solicitacoes(
        self, codigos_solicitacao: List[str]
    ) -> List[Dict[str, Any]]:
        """Retorna os exames recebidos de várias solicitações, para a lista da Recepção."""
        if not codigos_solicitacao:
            return []
        resultado = await self.session.execute(
            select(Exame)
            .where(Exame.codigo_solicitacao.in_(codigos_solicitacao), Exame.deleted_at.is_(None))
            .order_by(Exame.id)
        )
        return [_exame_para_dict(exame) for exame in resultado.scalars()]

    async def listar_nao_conformidades_pendentes_das_solicitacoes(
        self, codigos_solicitacao: List[str]
    ) -> List[Dict[str, Any]]:
        """Retorna as não conformidades aguardando nova amostra de várias solicitações."""
        if not codigos_solicitacao:
            return []
        resultado = await self.session.execute(
            select(NaoConformidade, MotivoNaoConformidade.descricao)
            .join(MotivoNaoConformidade, NaoConformidade.motivo_id == MotivoNaoConformidade.id)
            .where(
                NaoConformidade.codigo_solicitacao.in_(codigos_solicitacao),
                NaoConformidade.situacao == SITUACAO_NC_AGUARDANDO,
                NaoConformidade.deleted_at.is_(None),
            )
            .order_by(NaoConformidade.id)
        )
        return [_nao_conformidade_para_dict(registro, motivo) for registro, motivo in resultado.all()]

    async def listar_codigos_com_exame_recebido(self, tipo: str) -> List[str]:
        """Retorna os códigos das solicitações que já têm exame recebido do tipo informado."""
        resultado = await self.session.execute(
            select(Exame.codigo_solicitacao)
            .where(Exame.tipo == tipo, Exame.deleted_at.is_(None))
            .distinct()
        )
        return list(resultado.scalars())

    async def listar_tipos_recebidos(self) -> List[Tuple[str, str]]:
        """Retorna os pares (código da solicitação, tipo do exame) já recebidos no sistema."""
        resultado = await self.session.execute(
            select(Exame.codigo_solicitacao, Exame.tipo).where(Exame.deleted_at.is_(None)).distinct()
        )
        return [(codigo, tipo) for codigo, tipo in resultado.all()]

    async def _exame_completo(self, condicao: Any) -> Optional[Dict[str, Any]]:
        """Busca um exame pela condição e o retorna com amostras, procedimento e origem."""
        origem = aliased(Exame)
        resultado = await self.session.execute(
            select(Exame, ProcedimentoHp.descricao, origem.numero_interno)
            .outerjoin(ProcedimentoHp, Exame.procedimento_id == ProcedimentoHp.id)
            .outerjoin(origem, Exame.exame_origem_id == origem.id)
            .where(condicao, Exame.deleted_at.is_(None))
        )
        linha = resultado.first()
        if linha is None:
            return None
        exame, procedimento, numero_origem = linha
        amostras = await self._amostras_dos_exames([exame.id])
        return {
            **_exame_para_dict(exame),
            "procedimento": procedimento,
            "numero_exame_origem": numero_origem,
            "amostras": amostras.get(exame.id, []),
        }

    async def obter_exame(self, exame_id: int) -> Optional[Dict[str, Any]]:
        """Retorna o exame com as amostras e o procedimento, ou None."""
        return await self._exame_completo(Exame.id == exame_id)

    async def obter_exame_por_numero_interno(self, numero_interno: str) -> Optional[Dict[str, Any]]:
        """Retorna o exame com o nº interno informado, ou None."""
        return await self._exame_completo(Exame.numero_interno == numero_interno)

    async def _proximo_numero(self, prefixo: str, ano: int) -> int:
        """
        Incrementa a sequência do prefixo em um único comando, dentro da transação em andamento.

        A linha fica bloqueada até o commit, então duas requisições não recebem o mesmo
        número. Em um rollback, o incremento é desfeito e nenhum número é pulado.
        """
        comando = (
            sqlite_insert(SequenciaNumeroInterno)
            .values(tipo=prefixo, ano=ano, ultimo_numero=1)
            .on_conflict_do_update(
                index_elements=["tipo", "ano"],
                set_={"ultimo_numero": SequenciaNumeroInterno.ultimo_numero + 1},
            )
            .returning(SequenciaNumeroInterno.ultimo_numero)
        )
        resultado = await self.session.execute(comando)
        return resultado.scalar_one()

    async def _gravar_amostras(
        self, exame: Exame, dados_amostras: List[Dict[str, Any]], usuario: str, momento: datetime
    ) -> List[Amostra]:
        """Grava as amostras do exame e a conferência de cada uma, quando houver."""
        amostras: List[Amostra] = []
        for dados in dados_amostras:
            amostra = Amostra(
                exame_id=exame.id,
                numero_amostra=dados["numero_amostra"],
                bancada=dados["bancada"],
                sigla_exame=dados["sigla_exame"],
                nome_exame=dados["nome_exame"],
                descricao_material=dados["descricao_material"],
                descricao_informada=dados.get("descricao_informada"),
                cod_status_item=dados["cod_status_item"],
            )
            self.session.add(amostra)
            await self.session.flush()
            amostras.append(amostra)

            conferencia = dados.get("conferencia")
            if conferencia:
                self.session.add(
                    ConferenciaAmostra(
                        amostra_id=amostra.id,
                        sigla_confere=conferencia["sigla_confere"],
                        descricao_confere=conferencia["descricao_confere"],
                        recipientes_confere=conferencia["recipientes_confere"],
                        conferido_por=usuario,
                        conferido_em=momento,
                    )
                )
        await self.session.flush()
        return amostras

    async def _resolver_nao_conformidades(
        self, codigo_solicitacao: str, tipo: str, exame_id: int, usuario: str, momento: datetime
    ) -> List[int]:
        """Marca como recebidas depois as não conformidades pendentes do tipo e retorna os ids."""
        resultado = await self.session.execute(
            select(NaoConformidade)
            .where(
                NaoConformidade.codigo_solicitacao == codigo_solicitacao,
                NaoConformidade.tipo_exame == tipo,
                NaoConformidade.situacao == SITUACAO_NC_AGUARDANDO,
                NaoConformidade.deleted_at.is_(None),
            )
            .order_by(NaoConformidade.id)
        )
        pendentes = list(resultado.scalars())
        for registro in pendentes:
            registro.situacao = SITUACAO_NC_RECEBIDA_DEPOIS
            registro.resolvida_por = usuario
            registro.resolvida_em = momento
            registro.exame_id = exame_id
        await self.session.flush()
        return [registro.id for registro in pendentes]

    async def _executar_em_transacao(self, operacao: Callable[[], Awaitable[T]]) -> T:
        """Executa a operação em uma transação e a repete se o SQLite estiver ocupado."""
        for tentativa in range(1, MAX_TENTATIVAS + 1):
            try:
                resultado = await operacao()
                await self.session.commit()
                return resultado
            except OperationalError as erro:
                await self.session.rollback()
                if "locked" not in str(erro).lower() and "busy" not in str(erro).lower():
                    raise
                if tentativa == MAX_TENTATIVAS:
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail="O sistema está ocupado. Nada foi gravado; tente novamente.",
                    )
                await asyncio.sleep(ESPERA_ENTRE_TENTATIVAS_SEGUNDOS * tentativa)
            except Exception:
                await self.session.rollback()
                raise
        raise RuntimeError("Número de tentativas inválido.")

    async def _id_do_exame_recebido(self, codigo_solicitacao: str, tipo: str) -> Optional[int]:
        """Retorna o id do exame do tipo já recebido na solicitação, ou None."""
        resultado = await self.session.execute(
            select(Exame.id).where(
                Exame.codigo_solicitacao == codigo_solicitacao,
                Exame.tipo == tipo,
                Exame.deleted_at.is_(None),
            )
        )
        return resultado.scalar_one_or_none()

    async def registrar_recebimento(
        self,
        exames: List[Dict[str, Any]],
        usuario: str,
        momento: datetime,
    ) -> List[Dict[str, Any]]:
        """Grava os exames recebidos e gera o nº interno de cada um em uma única transação."""

        async def operacao() -> List[Dict[str, Any]]:
            """Gera os números e grava os exames, sem confirmar a transação."""
            gravados: List[Dict[str, Any]] = []
            ids_por_tipo: Dict[str, int] = {}
            for dados in exames:
                sequencial = await self._proximo_numero(dados["prefixo"], dados["ano"])
                exame_origem_id = None
                tipo_origem = dados.get("vincular_ao_tipo")
                if tipo_origem:
                    exame_origem_id = ids_por_tipo.get(tipo_origem) or await self._id_do_exame_recebido(
                        dados["codigo_solicitacao"], tipo_origem
                    )
                exame = Exame(
                    numero_interno=formatar_numero_interno(dados["prefixo"], sequencial, dados["ano"]),
                    tipo=dados["tipo"],
                    prefixo=dados["prefixo"],
                    ano=dados["ano"],
                    sequencial=sequencial,
                    codigo_solicitacao=dados["codigo_solicitacao"],
                    prontuario=dados["prontuario"],
                    origem=dados["origem"],
                    especialidade=dados["especialidade"],
                    unidade=dados["unidade"],
                    # CO nasce na Congelação (RF024); o externo de revisão ou de IHQ, na etapa escolhida (RF022).
                    etapa_atual=dados.get("etapa_atual") or ETAPA_RECEPCAO,
                    urgente=bool(dados.get("urgente")),
                    quantidade_pecas=dados.get("quantidade_pecas"),
                    procedimento_id=dados.get("procedimento_id"),
                    exame_origem_id=exame_origem_id,
                    referencia_hp=dados.get("referencia_hp"),
                    externo=bool(dados.get("externo")),
                    caminho_externo=dados.get("caminho_externo"),
                    etapa_inicial=dados.get("etapa_inicial"),
                    etapas_realizadas_fora=dados.get("etapas_realizadas_fora"),
                    referencia_externa=dados.get("referencia_externa"),
                    numero_cmce=dados.get("numero_cmce"),
                    recebido_por=usuario,
                    recebido_em=momento,
                )
                self.session.add(exame)
                await self.session.flush()
                ids_por_tipo[exame.tipo] = exame.id
                if dados.get("criar_congelacao"):
                    self.session.add(Congelacao(exame_id=exame.id, laudo_copiado_aghu=False))
                amostras = await self._gravar_amostras(exame, dados["amostras"], usuario, momento)
                resolvidas = await self._resolver_nao_conformidades(
                    dados["codigo_solicitacao"], dados["tipo"], exame.id, usuario, momento
                )
                gravados.append(
                    {
                        **_exame_para_dict(exame),
                        "amostras": [_amostra_para_dict(amostra) for amostra in amostras],
                        "nao_conformidades_resolvidas": resolvidas,
                    }
                )
            return gravados

        try:
            return await self._executar_em_transacao(operacao)
        except IntegrityError:
            # Outra requisição recebeu a mesma solicitação primeiro.
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=await self._detalhe_ja_recebida(exames[0]["codigo_solicitacao"]),
            )

    async def _detalhe_ja_recebida(self, codigo_solicitacao: str) -> str:
        """Monta a mensagem de recebimento duplicado com os números já existentes."""
        exames = await self.listar_exames_da_solicitacao(codigo_solicitacao)
        numeros = [exame["numero_interno"] for exame in exames]
        return f"Solicitação já recebida: {', '.join(numeros)}."

    async def registrar_nao_conformidades(
        self,
        registros: List[Dict[str, Any]],
        usuario: str,
        momento: datetime,
    ) -> List[Dict[str, Any]]:
        """Grava as não conformidades em uma única transação e as retorna com `id`."""

        async def operacao() -> List[Dict[str, Any]]:
            """Grava os registros, sem confirmar a transação."""
            gravados: List[NaoConformidade] = []
            for dados in registros:
                registro = NaoConformidade(
                    **dados,
                    registrado_por=usuario,
                    registrado_em=momento,
                )
                self.session.add(registro)
                gravados.append(registro)
            await self.session.flush()
            return [{**dados, "id": registro.id} for dados, registro in zip(registros, gravados)]

        return await self._executar_em_transacao(operacao)

    async def obter_nao_conformidade(self, nao_conformidade_id: int) -> Optional[Dict[str, Any]]:
        """Retorna a não conformidade com a descrição do motivo, ou None."""
        resultado = await self.session.execute(
            select(NaoConformidade, MotivoNaoConformidade.descricao)
            .join(MotivoNaoConformidade, NaoConformidade.motivo_id == MotivoNaoConformidade.id)
            .where(
                NaoConformidade.id == nao_conformidade_id,
                NaoConformidade.deleted_at.is_(None),
            )
        )
        linha = resultado.first()
        return _nao_conformidade_para_dict(*linha) if linha else None

    async def contar_impressoes(
        self,
        tipo: str,
        exame_id: Optional[int] = None,
        nao_conformidade_id: Optional[int] = None,
    ) -> int:
        """Conta as impressões já registradas do tipo para o exame ou para a não conformidade."""
        consulta = select(func.count(Impressao.id)).where(
            Impressao.tipo == tipo, Impressao.deleted_at.is_(None)
        )
        if exame_id is not None:
            consulta = consulta.where(Impressao.exame_id == exame_id)
        if nao_conformidade_id is not None:
            consulta = consulta.where(Impressao.nao_conformidade_id == nao_conformidade_id)
        return (await self.session.execute(consulta)).scalar_one()

    async def registrar_impressao(
        self, dados: Dict[str, Any], usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        """Grava uma impressão."""

        async def operacao() -> Dict[str, Any]:
            """Grava o registro, sem confirmar a transação."""
            registro = Impressao(**dados, registrado_por=usuario, registrado_em=momento)
            self.session.add(registro)
            await self.session.flush()
            return {**dados, "id": registro.id, "registrado_em": momento}

        return await self._executar_em_transacao(operacao)
