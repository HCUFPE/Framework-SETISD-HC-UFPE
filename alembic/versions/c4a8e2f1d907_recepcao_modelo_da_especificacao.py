"""Recepção no modelo da especificação (04-modelo-dados, seção 3.1)

Revision ID: c4a8e2f1d907
Revises: b7d4c1e9a2f0
Create Date: 2026-12-08 23:30:00.000000

- `exames` só depois do recebimento: sai o status DEVOLVIDO; nº interno `SIGLA-0000/AA`;
  novos `prefixo`, `etapa_atual` e `exame_origem_id`.
- `nao_conformidades` ligada à solicitação (ou à identificação do material), com `momento`,
  `acao`, `situacao` e `detalhamento` (antes `observacao`).
- `amostras` sem `recebida`: o exame é sempre recebido inteiro.
- Novas tabelas `siglas_exame` e `impressoes`; `exige_detalhamento` nos motivos.
- Prefixo do CCV passa a `CV` e as sequências passam a ser por prefixo (IHQ → IH, CCV → CV).

Escrita à mão, reconstruindo as tabelas (o SQLite não altera restrições no lugar). Os exames
DEVOLVIDO viram só a não conformidade, como manda o modelo.
"""
from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c4a8e2f1d907'
down_revision: Union[str, Sequence[str], None] = 'b7d4c1e9a2f0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (sigla, codigo_lab, procedimento, exige_descricao, prefixo)
SIGLAS = [
    ("APECR", "207", "Anatomopatológico geral", False, None),
    ("HPDER", "207", "Anatomopatológico geral", False, "HD"),
    ("MBIOP", "207", "Biópsia de mama", False, None),
    ("MPCIR", "207", "Peça de mama", False, None),
    ("COLUT", "207", None, False, None),
    ("COUT2", "207", None, False, None),
    ("CITO", "207", None, True, None),
    ("CONGE", "205", None, False, None),
    ("IMUHI", "209", None, False, None),
    ("CITOP", "203", None, False, None),
    ("CPMAM", "203", None, False, None),
    ("CCVM", "139", None, False, None),
]


def _tabelas_novas() -> None:
    """Cria `siglas_exame` e `impressoes` (se o startup ainda não as criou) e a carga das siglas."""
    existentes = set(sa.inspect(op.get_bind()).get_table_names())
    if 'siglas_exame' not in existentes:
        siglas = op.create_table(
            'siglas_exame',
            sa.Column('sigla', sa.String(), primary_key=True),
            sa.Column('codigo_lab', sa.String(), nullable=False),
            sa.Column('procedimento_id', sa.Integer(), sa.ForeignKey('procedimentos_hp.id'), nullable=True),
            sa.Column('exige_descricao', sa.Boolean(), nullable=False),
            sa.Column('prefixo', sa.String(), nullable=True),
            sa.Column('ativo', sa.Boolean(), nullable=False),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('deleted_at', sa.DateTime(), nullable=True),
        )
        ids = {
            descricao: id_
            for id_, descricao in op.get_bind().execute(sa.text("SELECT id, descricao FROM procedimentos_hp"))
        }
        agora = datetime.now(timezone.utc)
        op.bulk_insert(
            siglas,
            [
                {
                    "sigla": sigla,
                    "codigo_lab": lab,
                    "procedimento_id": ids.get(procedimento) if procedimento else None,
                    "exige_descricao": exige,
                    "prefixo": prefixo,
                    "ativo": True,
                    "created_at": agora,
                }
                for sigla, lab, procedimento, exige, prefixo in SIGLAS
            ],
        )
    if 'impressoes' not in existentes:
        op.create_table(
            'impressoes',
            sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column('tipo', sa.String(), nullable=False),
            sa.Column('exame_id', sa.Integer(), sa.ForeignKey('exames.id'), nullable=True),
            sa.Column('amostra_id', sa.Integer(), sa.ForeignKey('amostras.id'), nullable=True),
            sa.Column(
                'nao_conformidade_id', sa.Integer(), sa.ForeignKey('nao_conformidades.id'), nullable=True
            ),
            sa.Column('reimpressao', sa.Boolean(), nullable=False),
            sa.Column('registrado_por', sa.String(), nullable=False),
            sa.Column('registrado_em', sa.DateTime(), nullable=False),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('deleted_at', sa.DateTime(), nullable=True),
        )
        op.create_index('ix_impressoes_exame_id', 'impressoes', ['exame_id'])


def _nao_conformidades() -> None:
    """Reconstrói `nao_conformidades` no novo formato, ligada à solicitação."""
    op.create_table(
        'nao_conformidades_nova',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('codigo_solicitacao', sa.String(), nullable=True),
        sa.Column('identificacao_material', sa.Text(), nullable=True),
        sa.Column('tipo_exame', sa.String(), nullable=True),
        sa.Column('exame_id', sa.Integer(), sa.ForeignKey('exames.id'), nullable=True),
        sa.Column('momento', sa.String(), nullable=False),
        sa.Column('acao', sa.String(), nullable=False),
        sa.Column(
            'motivo_id', sa.Integer(), sa.ForeignKey('motivos_nao_conformidade.id'), nullable=False
        ),
        sa.Column('detalhamento', sa.Text(), nullable=True),
        sa.Column('numero_cmce', sa.String(), nullable=True),
        sa.Column('medico_solicitante', sa.String(), nullable=True),
        sa.Column('situacao', sa.String(), nullable=False),
        sa.Column('resolvida_por', sa.String(), nullable=True),
        sa.Column('resolvida_em', sa.DateTime(), nullable=True),
        sa.Column('registrado_por', sa.String(), nullable=False),
        sa.Column('registrado_em', sa.DateTime(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.CheckConstraint(
            "codigo_solicitacao IS NOT NULL OR identificacao_material IS NOT NULL",
            name='ck_nc_identificacao',
        ),
    )
    # A devolução resolvida aponta para o exame recebido depois, do mesmo tipo e solicitação.
    op.execute(
        """
        INSERT INTO nao_conformidades_nova (
            id, codigo_solicitacao, identificacao_material, tipo_exame, exame_id, momento, acao,
            motivo_id, detalhamento, numero_cmce, medico_solicitante, situacao, resolvida_por,
            resolvida_em, registrado_por, registrado_em, created_at, deleted_at
        )
        SELECT
            nc.id, e.codigo_solicitacao, NULL, e.tipo,
            CASE WHEN e.status = 'RECEBIDO' THEN e.id ELSE (
                SELECT r.id FROM exames r
                WHERE r.codigo_solicitacao = e.codigo_solicitacao AND r.tipo = e.tipo
                    AND r.status = 'RECEBIDO' AND r.deleted_at IS NULL
            ) END,
            'ANTES_RECEBIMENTO', 'DEVOLUCAO', nc.motivo_id, nc.observacao, nc.numero_cmce,
            nc.medico_solicitante,
            CASE WHEN nc.resolvida THEN 'RECEBIDA_DEPOIS' ELSE 'AGUARDANDO_NOVA_AMOSTRA' END,
            nc.resolvida_por, nc.resolvida_em, nc.registrado_por, nc.registrado_em,
            nc.registrado_em, nc.deleted_at
        FROM nao_conformidades nc
        JOIN exames e ON e.id = nc.exame_id
        """
    )
    op.drop_index('ix_nao_conformidades_exame_id', table_name='nao_conformidades')
    op.drop_table('nao_conformidades')
    op.rename_table('nao_conformidades_nova', 'nao_conformidades')
    op.create_index('ix_nao_conformidades_exame_id', 'nao_conformidades', ['exame_id'])
    op.create_index('ix_nao_conformidades_codigo_solicitacao', 'nao_conformidades', ['codigo_solicitacao'])


def _exames_e_amostras() -> None:
    """Remove os exames devolvidos e reconstrói `exames` e `amostras` no novo formato."""
    op.execute(
        "DELETE FROM conferencias_amostra WHERE amostra_id IN ("
        "SELECT a.id FROM amostras a JOIN exames e ON e.id = a.exame_id WHERE e.status = 'DEVOLVIDO')"
    )
    op.execute("DELETE FROM amostras WHERE exame_id IN (SELECT id FROM exames WHERE status = 'DEVOLVIDO')")
    op.execute("DELETE FROM exames WHERE status = 'DEVOLVIDO'")

    op.create_table(
        'exames_nova',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('numero_interno', sa.String(), nullable=False, unique=True),
        sa.Column('tipo', sa.String(), nullable=False),
        sa.Column('prefixo', sa.String(), nullable=False),
        sa.Column('ano', sa.Integer(), nullable=False),
        sa.Column('sequencial', sa.Integer(), nullable=False),
        sa.Column('codigo_solicitacao', sa.String(), nullable=False),
        sa.Column('prontuario', sa.String(), nullable=True),
        sa.Column('origem', sa.String(), nullable=False),
        sa.Column('especialidade', sa.String(), nullable=True),
        sa.Column('unidade', sa.String(), nullable=True),
        sa.Column('etapa_atual', sa.String(), nullable=False),
        sa.Column('urgente', sa.Boolean(), nullable=False),
        sa.Column('quantidade_pecas', sa.Integer(), nullable=True),
        sa.Column('procedimento_id', sa.Integer(), sa.ForeignKey('procedimentos_hp.id'), nullable=True),
        sa.Column('exame_origem_id', sa.Integer(), sa.ForeignKey('exames.id'), nullable=True),
        sa.Column('referencia_hp', sa.String(), nullable=True),
        sa.Column('recebido_por', sa.String(), nullable=False),
        sa.Column('recebido_em', sa.DateTime(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.UniqueConstraint('prefixo', 'ano', 'sequencial', name='uq_exame_prefixo_ano_sequencial'),
        sa.CheckConstraint(
            "quantidade_pecas IS NULL OR quantidade_pecas >= 1",
            name='ck_exame_quantidade_pecas',
        ),
    )
    # O prefixo vem do laboratório do tipo; o nº é reescrito no padrão da planilha.
    op.execute(
        """
        INSERT INTO exames_nova (
            id, numero_interno, tipo, prefixo, ano, sequencial, codigo_solicitacao, prontuario,
            origem, especialidade, unidade, etapa_atual, urgente, quantidade_pecas, procedimento_id,
            exame_origem_id, referencia_hp, recebido_por, recebido_em, created_at, deleted_at
        )
        SELECT
            e.id,
            p.prefixo || '-' || printf('%04d', e.sequencial) || '/' || printf('%02d', e.ano % 100),
            e.tipo, p.prefixo, e.ano, e.sequencial, e.codigo_solicitacao, e.prontuario, e.origem,
            e.especialidade, e.unidade, 'RECEPCAO', COALESCE(e.urgente, 0), e.quantidade_pecas,
            e.procedimento_id, NULL, e.referencia_hp, e.recebido_por, e.recebido_em, e.created_at,
            e.deleted_at
        FROM exames e
        JOIN (
            SELECT bancada, CASE bancada WHEN 'CCV' THEN 'CV' ELSE prefixo END AS prefixo
            FROM bancadas_laboratorio
        ) p ON p.bancada = e.tipo
        """
    )
    op.drop_index('uq_exame_solicitacao_tipo_recebido', table_name='exames')
    op.drop_index('ix_exames_prontuario', table_name='exames')
    op.drop_index('ix_exames_codigo_solicitacao', table_name='exames')
    op.drop_index('ix_exames_numero_interno', table_name='exames')
    op.drop_table('exames')
    op.rename_table('exames_nova', 'exames')
    op.create_index('ix_exames_codigo_solicitacao', 'exames', ['codigo_solicitacao'])
    op.create_index('ix_exames_prontuario', 'exames', ['prontuario'])
    op.create_index(
        'uq_exame_solicitacao_tipo_ativo',
        'exames',
        ['codigo_solicitacao', 'tipo'],
        unique=True,
        sqlite_where=sa.text("deleted_at IS NULL"),
    )

    op.create_table(
        'amostras_nova',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('exame_id', sa.Integer(), sa.ForeignKey('exames.id'), nullable=False),
        sa.Column('numero_amostra', sa.Integer(), nullable=False),
        sa.Column('bancada', sa.String(), nullable=False),
        sa.Column('sigla_exame', sa.String(), nullable=False),
        sa.Column('nome_exame', sa.String(), nullable=False),
        sa.Column('descricao_material', sa.Text(), nullable=True),
        sa.Column('descricao_informada', sa.Text(), nullable=True),
        sa.Column('cod_status_item', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.UniqueConstraint('exame_id', 'numero_amostra', name='uq_amostra_exame_numero'),
    )
    op.execute(
        """
        INSERT INTO amostras_nova (
            id, exame_id, numero_amostra, bancada, sigla_exame, nome_exame, descricao_material,
            descricao_informada, cod_status_item, created_at, deleted_at
        )
        SELECT id, exame_id, numero_amostra, bancada, sigla_exame, nome_exame, descricao_material,
            descricao_informada, cod_status_item, created_at, deleted_at
        FROM amostras
        """
    )
    op.drop_index('ix_amostras_exame_id', table_name='amostras')
    op.drop_table('amostras')
    op.rename_table('amostras_nova', 'amostras')
    op.create_index('ix_amostras_exame_id', 'amostras', ['exame_id'])


def upgrade() -> None:
    """Leva as tabelas da Recepção ao modelo da especificação."""
    with op.batch_alter_table('motivos_nao_conformidade') as tabela:
        tabela.add_column(
            sa.Column('exige_detalhamento', sa.Boolean(), nullable=False, server_default=sa.false())
        )
    op.execute("UPDATE motivos_nao_conformidade SET exige_detalhamento = 1 WHERE descricao = 'Outra'")
    op.execute("UPDATE bancadas_laboratorio SET prefixo = 'CV' WHERE bancada = 'CCV'")

    _nao_conformidades()
    _exames_e_amostras()

    # Sequências por prefixo. Antes eram por tipo, que só difere em IHQ e CCV.
    op.execute("UPDATE sequencias_numero_interno SET tipo = 'IH' WHERE tipo = 'IHQ'")
    op.execute("UPDATE sequencias_numero_interno SET tipo = 'CV' WHERE tipo = 'CCV'")

    _tabelas_novas()


def downgrade() -> None:
    """Não há volta: os exames devolvidos deixaram de existir como exame."""
    raise NotImplementedError(
        "A migração c4a8e2f1d907 não pode ser desfeita. Restaure o backup do banco local."
    )
