"""
Modelos de Microscopia, Laudos, Complementos, IHQ, Movimentações e Retificações.
================================================================================
Segue a seção 3.3, 3.7 e 3.9 de `docs/especificacao/04-modelo-dados.md`:
- `laudos`: laudos da Microscopia (HP/HD/CG/CCV) e do próprio IHQ (UC018, RF014);
- `pedidos_complemento`: novo recorte, coloração especial, revisão da peça, IHQ e rede terceirizada (RF023, RF017);
- `rodadas_ihq`, `rodadas_ihq_blocos`, `rodadas_ihq_anticorpos`: rotina técnica e resultados de anticorpos (RF013, UC017, UC018);
- `movimentacoes`: Livro de Protocolo Eletrônico (RF010, RF012);
- `retificacoes`: correções justificadas de registros assinados (RNF002, RNF004);
- `coloracoes` e `anticorpos`: listas controladas com carga inicial.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    event,
    text,
)

from ..resources.database import Base

# Tipos, situações e desfechos de laudo (`laudos`)
TIPO_LAUDO_DEFINITIVO = "DEFINITIVO"
TIPO_LAUDO_PROVISORIO = "PROVISORIO"
TIPO_LAUDO_ADENDO = "ADENDO"
TIPOS_LAUDO = (TIPO_LAUDO_DEFINITIVO, TIPO_LAUDO_PROVISORIO, TIPO_LAUDO_ADENDO)

SITUACAO_LAUDO_EM_ELABORACAO = "EM_ELABORACAO"
SITUACAO_LAUDO_PRE_LAUDO = "PRE_LAUDO"
SITUACAO_LAUDO_EM_DISCUSSAO = "EM_DISCUSSAO"
SITUACAO_LAUDO_APROVADO = "APROVADO"
SITUACOES_LAUDO_EDITAVEIS = (
    SITUACAO_LAUDO_EM_ELABORACAO,
    SITUACAO_LAUDO_PRE_LAUDO,
    SITUACAO_LAUDO_EM_DISCUSSAO,
)

DESFECHO_DIAGNOSTICO = "DIAGNOSTICO"
DESFECHO_AMOSTRA_INSUFICIENTE = "AMOSTRA_INSUFICIENTE"
DESFECHOS_LAUDO = (DESFECHO_DIAGNOSTICO, DESFECHO_AMOSTRA_INSUFICIENTE)

# Complementos (`pedidos_complemento`)
COMPLEMENTO_NOVO_RECORTE = "NOVO_RECORTE"
COMPLEMENTO_COLORACAO_ESPECIAL = "COLORACAO_ESPECIAL"
COMPLEMENTO_REVISAO_PECA = "REVISAO_PECA"
COMPLEMENTO_IHQ = "IHQ"
COMPLEMENTO_REDE_TERCEIRIZADA = "REDE_TERCEIRIZADA"
TIPOS_COMPLEMENTO = (
    COMPLEMENTO_NOVO_RECORTE,
    COMPLEMENTO_COLORACAO_ESPECIAL,
    COMPLEMENTO_REVISAO_PECA,
    COMPLEMENTO_IHQ,
    COMPLEMENTO_REDE_TERCEIRIZADA,
)

SITUACAO_COMPLEMENTO_ABERTO = "ABERTO"
SITUACAO_COMPLEMENTO_CONCLUIDO = "CONCLUIDO"
SITUACAO_COMPLEMENTO_CANCELADO = "CANCELADO"

# Rodadas de IHQ (`rodadas_ihq`)
IHQ_A_FAZER = "A_FAZER"
IHQ_EM_ANDAMENTO = "EM_ANDAMENTO"
IHQ_LAMINAS_PRONTAS = "LAMINAS_PRONTAS"

# Movimentações (`movimentacoes`)
MOV_ENCAMINHAMENTO = "ENCAMINHAMENTO"
MOV_RETORNO_ERRO = "RETORNO_ERRO"
MOV_RETORNO_CORRECAO = "RETORNO_CORRECAO"
MOV_RETORNO_APOS_CORRECAO = "RETORNO_APOS_CORRECAO"

COLORACOES_INICIAIS: List[Dict[str, Any]] = [
    {"sigla": "HE", "nome": "Hematoxilina e Eosina", "especial": False},
    {"sigla": "GI", "nome": "Giemsa", "especial": True},
    {"sigla": "PAS", "nome": "Ácido Periódico de Schiff (PAS)", "especial": True},
    {"sigla": "PAS-D", "nome": "PAS com Diástase", "especial": True},
    {"sigla": "ZN", "nome": "Ziehl-Neelsen", "especial": True},
    {"sigla": "TM", "nome": "Tricrômico de Masson", "especial": True},
    {"sigla": "GRO", "nome": "Grocott (Prata Metenamina)", "especial": True},
    {"sigla": "ALC", "nome": "Alcian Blue", "especial": True},
    {"sigla": "RET", "nome": "Reticulina", "especial": True},
    {"sigla": "PERLS", "nome": "Perls (Azul da Prússia)", "especial": True},
    {"sigla": "CONGO", "nome": "Vermelho Congo", "especial": True},
    {"sigla": "MUC", "nome": "Mucicarmin", "especial": True},
]

ANTICORPOS_INICIAIS: List[str] = [
    "AE1/AE3 (Pan-citoqueratina)",
    "ALK",
    "AMACR (P504S)",
    "Arginase-1",
    "ATRX",
    "Bcl-2",
    "Bcl-6",
    "BRAF V600E",
    "Calcitonina",
    "Calretinina",
    "CD3",
    "CD10",
    "CD15",
    "CD20",
    "CD30",
    "CD34",
    "CD45 (LCA)",
    "CD56",
    "CD68",
    "CD99",
    "CD117 (c-KIT)",
    "CDX2",
    "CEA",
    "CK5/6",
    "CK7",
    "CK19",
    "CK20",
    "Cromogranina A",
    "Desmina",
    "E-Caderina",
    "EMA",
    "GCDFP-15",
    "GFAP",
    "Glipicano-3",
    "GATA3",
    "HepPar-1",
    "HER2 (c-erbB-2)",
    "HMB-45",
    "IDH1 R132H",
    "Ki-67",
    "Mamoglobina",
    "Melan-A",
    "Miogenina",
    "MLH1",
    "MSH2",
    "MSH6",
    "MUC4",
    "MUM1",
    "Olig2",
    "p16",
    "p40",
    "p53",
    "p63",
    "PAX8",
    "PD-L1",
    "PMS2",
    "PSA",
    "RE (Receptor de Estrogênio)",
    "RP (Receptor de Progesterona)",
    "S100",
    "Sinaptofisina",
    "SMA (Actina de Músculo Liso)",
    "SOX10",
    "SS18-SSX",
    "Tireoglobulina",
    "TTF-1",
    "Vimentina",
    "WT1",
    "34betaE12",
]


def _agora_utc() -> datetime:
    """Retorna a data e a hora atuais em UTC."""
    return datetime.now(timezone.utc)


class Coloracao(Base):
    """Lista fechada de colorações (HE e colorações especiais)."""

    __tablename__ = "coloracoes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    sigla = Column(String, nullable=False, unique=True)
    nome = Column(String, nullable=False)
    especial = Column(Boolean, nullable=False, default=True, server_default=text("1"))
    ativo = Column(Boolean, nullable=False, default=True, server_default=text("1"))
    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


class Anticorpo(Base):
    """Lista fechada de anticorpos para Imuno-histoquímica (RF013)."""

    __tablename__ = "anticorpos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nome = Column(String, nullable=False, unique=True)
    ativo = Column(Boolean, nullable=False, default=True, server_default=text("1"))
    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


class Laudo(Base):
    """Laudo de Microscopia (HP/HD/CG/CCV) e laudo próprio do IHQ (RF013, RF014, UC018)."""

    __tablename__ = "laudos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    exame_id = Column(Integer, ForeignKey("exames.id"), nullable=False, index=True)
    tipo = Column(String, nullable=False, default=TIPO_LAUDO_DEFINITIVO)
    situacao = Column(String, nullable=False, default=SITUACAO_LAUDO_EM_ELABORACAO)
    desfecho = Column(String, nullable=True)
    texto = Column(Text, nullable=True)
    microscopia_texto = Column(Text, nullable=True)
    comentario_residente = Column(Text, nullable=True)
    liberar_com_hp = Column(Boolean, nullable=False, default=False, server_default=text("0"))
    residente = Column(String, nullable=True)
    patologista = Column(String, nullable=True)
    digitado_em = Column(DateTime, nullable=True)
    pre_laudo_em = Column(DateTime, nullable=True)
    aprovado_em = Column(DateTime, nullable=True)
    laudo_copiado_aghu = Column(Boolean, nullable=False, default=False, server_default=text("0"))
    laudo_copiado_por = Column(String, nullable=True)
    laudo_copiado_em = Column(DateTime, nullable=True)
    registrado_por = Column(String, nullable=False)
    registrado_em = Column(DateTime, nullable=False, default=_agora_utc)
    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


class PedidoComplemento(Base):
    """Solicitações de complemento na Microscopia (RF023, RF013, RF017)."""

    __tablename__ = "pedidos_complemento"
    __table_args__ = (
        CheckConstraint(
            "qtde_laminas_novas IS NULL OR qtde_laminas_novas >= 0",
            name="ck_complemento_qtde_laminas",
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    exame_id = Column(Integer, ForeignKey("exames.id"), nullable=False, index=True)
    tipo = Column(String, nullable=False)
    etapa_destino = Column(String, nullable=True)
    cassete_id = Column(Integer, ForeignKey("cassetes.id"), nullable=True)
    coloracao_id = Column(Integer, ForeignKey("coloracoes.id"), nullable=True)
    instituicao_externa = Column(String, nullable=True)
    descricao = Column(Text, nullable=True)
    qtde_laminas_novas = Column(Integer, nullable=True)
    situacao = Column(String, nullable=False, default=SITUACAO_COMPLEMENTO_ABERTO)
    exame_gerado_id = Column(Integer, ForeignKey("exames.id"), nullable=True)
    arquivo_pdf_nome = Column(String, nullable=True)
    arquivo_pdf_caminho = Column(String, nullable=True)
    data_laudo_externo = Column(String, nullable=True)
    material_devolvido = Column(Boolean, nullable=False, default=False, server_default=text("0"))
    registrado_por = Column(String, nullable=False)
    registrado_em = Column(DateTime, nullable=False, default=_agora_utc)
    concluido_por = Column(String, nullable=True)
    concluido_em = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


class RodadaIhq(Base):
    """Rotina técnica da Imuno-histoquímica (RF013, UC017)."""

    __tablename__ = "rodadas_ihq"
    __table_args__ = (
        UniqueConstraint("exame_id", "numero", name="uq_rodada_ihq_exame_numero"),
        CheckConstraint(
            "qtde_laminas IS NULL OR qtde_laminas >= 1",
            name="ck_rodada_ihq_qtde_laminas",
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    exame_id = Column(Integer, ForeignKey("exames.id"), nullable=False, index=True)
    numero = Column(Integer, nullable=False, default=1)
    pedido_complemento_id = Column(Integer, ForeignKey("pedidos_complemento.id"), nullable=True)
    situacao = Column(String, nullable=False, default=IHQ_A_FAZER)
    tecnico_id = Column(String, nullable=True)
    qtde_laminas = Column(Integer, nullable=True)
    concluida_em = Column(DateTime, nullable=True)
    registrado_por = Column(String, nullable=False)
    registrado_em = Column(DateTime, nullable=False, default=_agora_utc)
    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


class RodadaIhqBloco(Base):
    """Blocos do HP usados em uma rodada de IHQ."""

    __tablename__ = "rodadas_ihq_blocos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    rodada_id = Column(Integer, ForeignKey("rodadas_ihq.id"), nullable=False, index=True)
    cassete_id = Column(Integer, ForeignKey("cassetes.id"), nullable=True)
    identificacao = Column(String, nullable=True)
    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


class RodadaIhqAnticorpo(Base):
    """Anticorpos aplicados na rodada de IHQ e seus resultados no laudo (UC017, UC018)."""

    __tablename__ = "rodadas_ihq_anticorpos"
    __table_args__ = (
        UniqueConstraint("rodada_id", "anticorpo_id", name="uq_rodada_anticorpo"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    rodada_id = Column(Integer, ForeignKey("rodadas_ihq.id"), nullable=False, index=True)
    anticorpo_id = Column(Integer, ForeignKey("anticorpos.id"), nullable=False)
    resultado = Column(Text, nullable=True)
    percentual_celulas = Column(String, nullable=True)
    intensidade = Column(String, nullable=True)
    padrao = Column(String, nullable=True)
    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


class Movimentacao(Base):
    """Livro de Protocolo Eletrônico: encaminhamentos e retornos entre setores (RF010, RF012)."""

    __tablename__ = "movimentacoes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    exame_id = Column(Integer, ForeignKey("exames.id"), nullable=False, index=True)
    tipo = Column(String, nullable=False)
    etapa_origem = Column(String, nullable=False)
    etapa_destino = Column(String, nullable=False)
    etapa_retorno = Column(String, nullable=True)
    motivo = Column(Text, nullable=True)
    registrado_por = Column(String, nullable=False)
    registrado_em = Column(DateTime, nullable=False, default=_agora_utc)
    recebido_por = Column(String, nullable=True)
    recebido_em = Column(DateTime, nullable=True)
    observacao = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


class Retificacao(Base):
    """Correção justificada de registro assinado (RNF002, RNF004, RF014)."""

    __tablename__ = "retificacoes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    tabela = Column(String, nullable=False)
    registro_id = Column(Integer, nullable=False)
    justificativa = Column(Text, nullable=False)
    audit_log_id = Column(Integer, ForeignKey("audit_logs.id"), nullable=True)
    registrado_por = Column(String, nullable=False)
    registrado_em = Column(DateTime, nullable=False, default=_agora_utc)
    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


@event.listens_for(Coloracao.__table__, "after_create")
def _carregar_coloracoes_iniciais(target: Any, connection: Any, **_: Any) -> None:
    """Grava a lista fechada inicial de colorações na criação da tabela."""
    agora = _agora_utc().replace(tzinfo=None)
    connection.execute(
        target.insert(),
        [{**dados, "ativo": True, "created_at": agora} for dados in COLORACOES_INICIAIS],
    )


@event.listens_for(Anticorpo.__table__, "after_create")
def _carregar_anticorpos_iniciais(target: Any, connection: Any, **_: Any) -> None:
    """Grava a lista fechada inicial de anticorpos de IHQ na criação da tabela."""
    agora = _agora_utc().replace(tzinfo=None)
    connection.execute(
        target.insert(),
        [{"nome": nome, "ativo": True, "created_at": agora} for nome in ANTICORPOS_INICIAIS],
    )
