"""
Modelos do recebimento e da conferência de amostras na Recepção.
================================================================
Dados próprios do sistema, gravados no banco local. Os dados do paciente continuam
no AGHU: aqui fica só o prontuário, e o nome e as informações clínicas nunca são gravados.

Segue a seção 3.1 de docs/especificacao/04-modelo-dados.md:
- o exame só existe depois do recebimento, sempre com todas as suas amostras;
- a não conformidade anterior ao recebimento fica só em `nao_conformidades`, ligada à
  solicitação (ou à identificação do material, quando ele chega sem solicitação).
"""

from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    event,
    text,
)

from ..resources.database import Base

ETAPA_RECEPCAO = "RECEPCAO"
ETAPA_MACROSCOPIA = "MACROSCOPIA"
ETAPA_PROCESSAMENTO = "PROCESSAMENTO"
ETAPA_MICROSCOPIA = "MICROSCOPIA"
ETAPA_IHQ = "IHQ"
ETAPA_CONGELACAO = "CONGELACAO"  # Fila própria do CO, separada da Microscopia (RF024).
ETAPA_ARQUIVO = "ARQUIVO"
# Fora das filas (UC004, UC010). O estornado volta a ser recebível e mantém o nº interno;
# o cancelado sai do fluxo de vez. A etapa em que estava fica no fluxo e na auditoria.
ETAPA_ESTORNADO = "ESTORNADO"
ETAPA_CANCELADO = "CANCELADO"

# Como o material do Paciente Externo chegou (RF022).
CAMINHO_FRASCO = "FRASCO"
CAMINHO_REVISAO = "REVISAO"
CAMINHO_IHQ_EXTERNA = "IHQ_EXTERNA"

MOMENTO_ANTES_RECEBIMENTO = "ANTES_RECEBIMENTO"
MOMENTO_APOS_RECEBIMENTO = "APOS_RECEBIMENTO"
ACAO_DEVOLUCAO = "DEVOLUCAO"
ACAO_ESTORNO = "ESTORNO"
ACAO_CANCELAMENTO = "CANCELAMENTO"
SITUACAO_NC_AGUARDANDO = "AGUARDANDO_NOVA_AMOSTRA"
SITUACAO_NC_RECEBIDA_DEPOIS = "RECEBIDA_DEPOIS"
SITUACAO_NC_NOVA_SOLICITACAO = "NOVA_SOLICITACAO"

IMPRESSAO_ETIQUETA = "ETIQUETA"
IMPRESSAO_FICHA = "FICHA"
IMPRESSAO_TERMO_NC = "TERMO_NC"

MOTIVO_OUTRA = "Outra"

# Motivos do estorno e do cancelamento depois do recebimento (UC004, UC010). Ficam na mesma tabela
# dos motivos, mas inativos, para não aparecerem na devolução da Recepção; "Outra" é a da lista geral.
MOTIVOS_ESTORNO = [
    "Recebido por engano",
    "Material de outra solicitação ou de outro paciente",
    "Falta de amostra percebida depois do recebimento",
    "Acondicionamento inadequado ou sem fixador",
    MOTIVO_OUTRA,
]
MOTIVOS_CANCELAMENTO = [
    "Cancelado no AGHU (status CA)",
    "Exame solicitado em duplicidade",
    "Cancelado a pedido do médico solicitante",
    "Material insuficiente ou inadequado para o exame",
    MOTIVO_OUTRA,
]

# Cargas iniciais. Depois de criadas, as listas passam a valer pelo banco, sem regra no código.
MOTIVOS_INICIAIS = [
    "Amostra sem solicitação ou sem etiqueta do AGHU",
    "Solicitação do exame não corresponde ao tipo de material enviado",
    "Falta descrição do material no frasco",
    "Etiqueta, identificação do paciente na peça ou requisição ilegível(is)",
    "Numeração dos frascos não corresponde à numeração do AGHU",
    "Quantidade de material não confere com a solicitação do AGHU",
    "Informações do material divergentes no frasco e no AGHU",
    "Falta carimbo e/ou assinatura do médico responsável",
    "Acondicionamento inadequado ou sem fixador",
    "Várias solicitações do mesmo exame em códigos diferentes",
    "Peças não descritas no campo de informações clínicas",
    "Formulário do SISCAN incompleto ou ausente",
    "Sem agendamento no sistema CMCE (SES-PE)",
    MOTIVO_OUTRA,
]

BANCADAS_INICIAIS: List[Dict[str, Any]] = [
    {"codigo_lab": "207", "bancada": "HP", "prefixo": "HP"},
    {"codigo_lab": "203", "bancada": "CG", "prefixo": "CG"},
    {"codigo_lab": "139", "bancada": "CCV", "prefixo": "CV"},
    {"codigo_lab": "205", "bancada": "CO", "prefixo": "CO"},
    {"codigo_lab": "209", "bancada": "IHQ", "prefixo": "IH"},
]

STATUS_ITEM_INICIAIS: List[Dict[str, Any]] = [
    {"codigo": "AC", "descricao": "A COLETAR", "permite_recebimento": True},
    {"codigo": "EC", "descricao": "EM COLETA", "permite_recebimento": True},
    {"codigo": "CO", "descricao": "COLETADO", "permite_recebimento": True},
    {"codigo": "AE", "descricao": "AREA EXECUTORA", "permite_recebimento": True},
    {"codigo": "PE", "descricao": "PENDENTE", "permite_recebimento": True},
    {"codigo": "EX", "descricao": "EXECUTANDO", "permite_recebimento": False},
    {"codigo": "LI", "descricao": "LIBERADO", "permite_recebimento": False},
    {"codigo": "CA", "descricao": "CANCELADO", "permite_recebimento": False},
]

PROCEDIMENTOS_HP_INICIAIS = [
    "Peça de mama",
    "Biópsia de mama",
    "Peça de colo uterino",
    "Biópsia de colo uterino",
    "Anatomopatológico geral",
]

# Seção 1.2 do modelo de dados. `procedimento` é a descrição em PROCEDIMENTOS_HP_INICIAIS;
# as siglas de colo uterino ficam sem procedimento até a equipe confirmar biópsia ou peça.
SIGLAS_INICIAIS: List[Dict[str, Any]] = [
    {"sigla": "APECR", "codigo_lab": "207", "procedimento": "Anatomopatológico geral", "exige_descricao": False, "prefixo": None},
    {"sigla": "HPDER", "codigo_lab": "207", "procedimento": "Anatomopatológico geral", "exige_descricao": False, "prefixo": "HD"},
    {"sigla": "MBIOP", "codigo_lab": "207", "procedimento": "Biópsia de mama", "exige_descricao": False, "prefixo": None},
    {"sigla": "MPCIR", "codigo_lab": "207", "procedimento": "Peça de mama", "exige_descricao": False, "prefixo": None},
    {"sigla": "COLUT", "codigo_lab": "207", "procedimento": None, "exige_descricao": False, "prefixo": None},
    {"sigla": "COUT2", "codigo_lab": "207", "procedimento": None, "exige_descricao": False, "prefixo": None},
    {"sigla": "CITO", "codigo_lab": "207", "procedimento": None, "exige_descricao": True, "prefixo": None},
    {"sigla": "CONGE", "codigo_lab": "205", "procedimento": None, "exige_descricao": False, "prefixo": None},
    {"sigla": "IMUHI", "codigo_lab": "209", "procedimento": None, "exige_descricao": False, "prefixo": None},
    {"sigla": "CITOP", "codigo_lab": "203", "procedimento": None, "exige_descricao": False, "prefixo": None},
    {"sigla": "CPMAM", "codigo_lab": "203", "procedimento": None, "exige_descricao": False, "prefixo": None},
    {"sigla": "CCVM", "codigo_lab": "139", "procedimento": None, "exige_descricao": False, "prefixo": None},
]


def _agora_utc() -> datetime:
    """Retorna a data e a hora atuais em UTC."""
    return datetime.now(timezone.utc)


def formatar_numero_interno(prefixo: str, sequencial: int, ano: int) -> str:
    """Formata o nº interno exatamente como na planilha: `SIGLA-0000/AA` (RF005)."""
    return f"{prefixo}-{sequencial:04d}/{ano % 100:02d}"


class BancadaLaboratorio(Base):
    """Tipo do exame e prefixo do nº interno de cada laboratório do AGHU (`codigo_lab`)."""

    __tablename__ = "bancadas_laboratorio"

    codigo_lab = Column(String, primary_key=True)
    bancada = Column(String, nullable=False, unique=True)  # Tipo do exame: HP, CO, IHQ, CG, CCV
    prefixo = Column(String, nullable=False)  # HP, CO, IH, CG, CV
    ativo = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


class StatusItemAghu(Base):
    """Status de item do AGHU e se ele permite o recebimento da amostra."""

    __tablename__ = "status_item_aghu"

    codigo = Column(String, primary_key=True)
    descricao = Column(String, nullable=False)  # Nome usado no AGHU (RNF003).
    permite_recebimento = Column(Boolean, nullable=False)
    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


class ProcedimentoHp(Base):
    """Procedimento de faturamento do HP (lista configurável)."""

    __tablename__ = "procedimentos_hp"

    id = Column(Integer, primary_key=True, autoincrement=True)
    descricao = Column(String, nullable=False, unique=True)
    ativo = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


class SiglaExame(Base):
    """Sigla do AGHU: procedimento sugerido, descrição obrigatória e prefixo próprio (`HD`)."""

    __tablename__ = "siglas_exame"

    sigla = Column(String, primary_key=True)
    codigo_lab = Column(String, nullable=False)
    procedimento_id = Column(Integer, ForeignKey("procedimentos_hp.id"), nullable=True)
    exige_descricao = Column(Boolean, nullable=False, default=False)
    prefixo = Column(String, nullable=True)  # Substitui o prefixo do laboratório.
    ativo = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


class Exame(Base):
    """Exame de um tipo de uma solicitação do AGHU. Só existe depois do recebimento."""

    __tablename__ = "exames"
    __table_args__ = (
        UniqueConstraint("prefixo", "ano", "sequencial", name="uq_exame_prefixo_ano_sequencial"),
        CheckConstraint(
            "quantidade_pecas IS NULL OR quantidade_pecas >= 1",
            name="ck_exame_quantidade_pecas",
        ),
        # Impede dois recebimentos do mesmo tipo, mesmo com leituras simultâneas.
        Index(
            "uq_exame_solicitacao_tipo_ativo",
            "codigo_solicitacao",
            "tipo",
            unique=True,
            sqlite_where=text("deleted_at IS NULL"),
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    numero_interno = Column(String, nullable=False, unique=True)  # Ex.: "HP-0001/26".
    tipo = Column(String, nullable=False)  # HP, CO, IHQ, CG, CCV
    prefixo = Column(String, nullable=False)  # Sequência usada: HP, HD, CO, IH, CG, CV
    ano = Column(Integer, nullable=False)
    sequencial = Column(Integer, nullable=False)
    codigo_solicitacao = Column(String, nullable=False, index=True)
    prontuario = Column(String, nullable=True, index=True)  # Paciente Externo pode vir sem.
    origem = Column(String, nullable=False)
    especialidade = Column(String, nullable=True)  # Clínica; Paciente Externo vem sem.
    unidade = Column(String, nullable=True)  # Andar ou ambulatório.
    etapa_atual = Column(String, nullable=False, default=ETAPA_RECEPCAO)
    urgente = Column(Boolean, nullable=False, default=False)  # CO sempre urgente (RF021).
    quantidade_pecas = Column(Integer, nullable=True)  # Obrigatório ao receber HP.
    procedimento_id = Column(Integer, ForeignKey("procedimentos_hp.id"), nullable=True)
    exame_origem_id = Column(Integer, ForeignKey("exames.id"), nullable=True)  # IHQ → HP (RF013).
    referencia_hp = Column(String, nullable=True)  # HP anterior ao sistema, ex.: "HP-2025/24".
    # Exame externo, origem Paciente Externo (RF006, RF022).
    externo = Column(Boolean, nullable=False, default=False, server_default=text("0"))
    caminho_externo = Column(String, nullable=True)  # FRASCO, REVISAO ou IHQ_EXTERNA.
    etapa_inicial = Column(String, nullable=True)  # MICROSCOPIA na revisão, IHQ na IHQ externa.
    etapas_realizadas_fora = Column(JSON, nullable=True)  # Lista: MACROSCOPIA, PROCESSAMENTO.
    referencia_externa = Column(String, nullable=True)  # Exame de origem na outra instituição.
    numero_cmce = Column(String, nullable=True)  # Agendamento na regulação (CMCE).
    recebido_por = Column(String, nullable=False)
    recebido_em = Column(DateTime, nullable=False)
    liberado_em = Column(DateTime, nullable=True)  # Liberação oficial detectada/registrada do AGHU.
    arquivado_em = Column(DateTime, nullable=True)  # Encerramento/envio para o Arquivo.
    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


class Congelacao(Base):
    """
    Congelação de um exame CO, no lugar da aba "Congela" da planilha (RF024, UC014).

    Nome, registro, sexo, material e data vêm do AGHU e não são gravados aqui. O laudo é copiado
    para o AGHU pelo usuário; o sistema só guarda a marcação de que foi registrado lá.
    """

    __tablename__ = "congelacoes"
    __table_args__ = (
        UniqueConstraint("exame_id", name="uq_congelacao_exame"),
        CheckConstraint("qtde_laminas IS NULL OR qtde_laminas >= 1", name="ck_congelacao_qtde_laminas"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    exame_id = Column(Integer, ForeignKey("exames.id"), nullable=False)
    residente_id = Column(String, nullable=True)  # Login do residente.
    patologista_id = Column(String, nullable=True)  # Login do patologista responsável.
    qtde_laminas = Column(Integer, nullable=True)
    laudo_texto = Column(Text, nullable=True)
    laudo_copiado_aghu = Column(Boolean, nullable=False, default=False, server_default=text("0"))
    laudo_copiado_por = Column(String, nullable=True)
    laudo_copiado_em = Column(DateTime, nullable=True)
    concluido_em = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_agora_utc, nullable=False)


class Amostra(Base):
    """Amostra de um exame, com os dados copiados do AGHU no momento do recebimento."""

    __tablename__ = "amostras"
    __table_args__ = (
        UniqueConstraint("exame_id", "numero_amostra", name="uq_amostra_exame_numero"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    exame_id = Column(Integer, ForeignKey("exames.id"), nullable=False, index=True)
    numero_amostra = Column(Integer, nullable=False)  # Pode ter lacunas na solicitação.
    bancada = Column(String, nullable=False)
    sigla_exame = Column(String, nullable=False)  # Sigla do AGHU, ex.: APECR.
    nome_exame = Column(String, nullable=False)
    descricao_material = Column(Text, nullable=True)  # Vazia no AGHU em algumas siglas.
    descricao_informada = Column(Text, nullable=True)  # Preenchida se o AGHU vier sem descrição.
    cod_status_item = Column(String, nullable=False)  # Status no AGHU no momento do registro.
    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


class ConferenciaAmostra(Base):
    """Checklist do recebimento (RF004), gravado em cada amostra do exame."""

    __tablename__ = "conferencias_amostra"
    __table_args__ = (UniqueConstraint("amostra_id", name="uq_conferencia_amostra"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    amostra_id = Column(Integer, ForeignKey("amostras.id"), nullable=False)
    sigla_confere = Column(Boolean, nullable=False)
    descricao_confere = Column(Boolean, nullable=False)
    recipientes_confere = Column(Boolean, nullable=False)
    conferido_por = Column(String, nullable=False)
    conferido_em = Column(DateTime, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


class MotivoNaoConformidade(Base):
    """Motivo padronizado de não conformidade (lista configurável)."""

    __tablename__ = "motivos_nao_conformidade"

    id = Column(Integer, primary_key=True, autoincrement=True)
    descricao = Column(String, nullable=False, unique=True)
    exige_detalhamento = Column(Boolean, nullable=False, default=False)  # Só "Outra".
    ativo = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


class NaoConformidade(Base):
    """Não conformidade, antes ou depois do recebimento (RF011, UC004). Nunca é apagada."""

    __tablename__ = "nao_conformidades"
    __table_args__ = (
        CheckConstraint(
            "codigo_solicitacao IS NOT NULL OR identificacao_material IS NOT NULL",
            name="ck_nc_identificacao",
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    codigo_solicitacao = Column(String, nullable=True, index=True)  # Nulo sem solicitação.
    identificacao_material = Column(Text, nullable=True)  # Obrigatória sem solicitação.
    tipo_exame = Column(String, nullable=True)  # HP, CO, IHQ, CG ou CCV; nulo se desconhecido.
    exame_id = Column(Integer, ForeignKey("exames.id"), nullable=True, index=True)
    momento = Column(String, nullable=False)  # ANTES_RECEBIMENTO ou APOS_RECEBIMENTO
    acao = Column(String, nullable=False)  # DEVOLUCAO, ESTORNO ou CANCELAMENTO
    motivo_id = Column(Integer, ForeignKey("motivos_nao_conformidade.id"), nullable=False)
    detalhamento = Column(Text, nullable=True)  # Obrigatório só com o motivo "Outra".
    numero_cmce = Column(String, nullable=True)  # Não vem do AGHU.
    medico_solicitante = Column(String, nullable=True)  # Não vem do AGHU; pode estar ilegível.
    situacao = Column(String, nullable=False)  # "Resolveu?" da planilha.
    resolvida_por = Column(String, nullable=True)
    resolvida_em = Column(DateTime, nullable=True)
    registrado_por = Column(String, nullable=False)
    registrado_em = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


class Impressao(Base):
    """Registro de impressão de etiqueta, ficha de trabalho ou termo de não conformidade."""

    __tablename__ = "impressoes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    tipo = Column(String, nullable=False)  # ETIQUETA, FICHA ou TERMO_NC
    exame_id = Column(Integer, ForeignKey("exames.id"), nullable=True, index=True)
    amostra_id = Column(Integer, ForeignKey("amostras.id"), nullable=True)  # Nula: todas.
    nao_conformidade_id = Column(Integer, ForeignKey("nao_conformidades.id"), nullable=True)
    reimpressao = Column(Boolean, nullable=False, default=False)
    registrado_por = Column(String, nullable=False)
    registrado_em = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


class SequenciaNumeroInterno(Base):
    """Último nº interno usado, por prefixo e por ano (RF005)."""

    __tablename__ = "sequencias_numero_interno"

    tipo = Column(String, primary_key=True)  # Prefixo da sequência: HP, HD, CO, IH, CG, CV
    ano = Column(Integer, primary_key=True)
    ultimo_numero = Column(Integer, nullable=False)


# As tabelas nascem do create_all no startup, então a carga inicial acompanha a criação.
@event.listens_for(MotivoNaoConformidade.__table__, "after_create")
def _carregar_motivos_iniciais(target: Any, connection: Any, **_: Any) -> None:
    """Grava os motivos iniciais quando a tabela é criada."""
    connection.execute(
        target.insert(),
        [
            {"descricao": descricao, "ativo": True, "exige_detalhamento": descricao == MOTIVO_OUTRA}
            for descricao in MOTIVOS_INICIAIS
        ],
    )


@event.listens_for(BancadaLaboratorio.__table__, "after_create")
def _carregar_bancadas_iniciais(target: Any, connection: Any, **_: Any) -> None:
    """Grava o mapeamento inicial de laboratório para tipo de exame quando a tabela é criada."""
    connection.execute(target.insert(), [{**dados, "ativo": True} for dados in BANCADAS_INICIAIS])


@event.listens_for(StatusItemAghu.__table__, "after_create")
def _carregar_status_iniciais(target: Any, connection: Any, **_: Any) -> None:
    """Grava os status de item do AGHU quando a tabela é criada."""
    connection.execute(target.insert(), STATUS_ITEM_INICIAIS)


@event.listens_for(ProcedimentoHp.__table__, "after_create")
def _carregar_procedimentos_iniciais(target: Any, connection: Any, **_: Any) -> None:
    """Grava os procedimentos de HP quando a tabela é criada."""
    connection.execute(
        target.insert(),
        [{"descricao": descricao, "ativo": True} for descricao in PROCEDIMENTOS_HP_INICIAIS],
    )


@event.listens_for(SiglaExame.__table__, "after_create")
def _carregar_siglas_iniciais(target: Any, connection: Any, **_: Any) -> None:
    """
    Grava as siglas da seção 1.2 quando a tabela é criada.

    `procedimentos_hp` é criada antes (a sigla tem chave estrangeira para ela), então o id do
    procedimento é buscado pela descrição.
    """
    ids = {
        descricao: id_
        for id_, descricao in connection.execute(
            text("SELECT id, descricao FROM procedimentos_hp")
        )
    }
    connection.execute(
        target.insert(),
        [
            {
                "sigla": dados["sigla"],
                "codigo_lab": dados["codigo_lab"],
                "procedimento_id": ids.get(dados["procedimento"]) if dados["procedimento"] else None,
                "exige_descricao": dados["exige_descricao"],
                "prefixo": dados["prefixo"],
                "ativo": True,
            }
            for dados in SIGLAS_INICIAIS
        ],
    )
