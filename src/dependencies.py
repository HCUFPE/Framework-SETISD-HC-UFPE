import os
from typing import Callable
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from .providers.interfaces.paciente_provider_interface import PacienteProviderInterface
from .providers.implementations.paciente_postgres_provider import PacientePostgresProvider
from .providers.implementations.paciente_csv_provider import PacienteCsvProvider
from .resources.database import get_aghu_db_session

# 1. Funções "getter" simples e independentes (privadas por convenção)
def _get_paciente_postgres_provider(
    session: AsyncSession = Depends(get_aghu_db_session)
) -> PacienteProviderInterface:
    return PacientePostgresProvider(session=session)

def _get_paciente_csv_provider() -> PacienteProviderInterface:
    csv_path = os.getenv("PACIENTE_CSV_PATH", "data/pacientes.csv")
    return PacienteCsvProvider(csv_path=csv_path)

# 2. A FÁBRICA: A única função que o roteador vai conhecer.
def get_paciente_provider(strategy: str) -> Callable[..., PacienteProviderInterface]:
    """
    Esta é uma fábrica. Baseado na string 'strategy', ela não retorna o provedor,
    mas sim a FUNÇÃO DE DEPENDÊNCIA correta que o FastAPI deve usar.
    """
    if strategy.upper() == "POSTGRES":
        return _get_paciente_postgres_provider
    elif strategy.upper() == "CSV":
        return _get_paciente_csv_provider
    else:
        raise ValueError(f"Estratégia de provedor desconhecida: {strategy}")


# --- Recebimento de Amostras ---
from .providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface
from .providers.implementations.solicitacao_postgres_provider import SolicitacaoPostgresProvider
from .providers.implementations.solicitacao_csv_provider import SolicitacaoCsvProvider
from .providers.interfaces.recebimento_provider_interface import RecebimentoProviderInterface
from .providers.implementations.recebimento_sqlalchemy_provider import RecebimentoSqlalchemyProvider
from .resources.database import get_app_db_session


def _get_solicitacao_postgres_provider(
    session: AsyncSession = Depends(get_aghu_db_session)
) -> SolicitacaoProviderInterface:
    """Fornece o provider de leitura de solicitações direto no AGHU."""
    return SolicitacaoPostgresProvider(session=session)


def _get_solicitacao_csv_provider() -> SolicitacaoProviderInterface:
    """Fornece o provider de leitura de solicitações a partir do CSV exportado do AGHU."""
    csv_path = os.getenv("SOLICITACAO_CSV_PATH", "data/solicitacoes_aghu_exemplo.csv")
    return SolicitacaoCsvProvider(csv_path=csv_path)


def get_solicitacao_provider(strategy: str) -> Callable[..., SolicitacaoProviderInterface]:
    """Fábrica: retorna a função de dependência do provider de solicitações escolhido."""
    if strategy.upper() == "POSTGRES":
        return _get_solicitacao_postgres_provider
    elif strategy.upper() == "CSV":
        return _get_solicitacao_csv_provider
    else:
        raise ValueError(f"Estratégia de provedor desconhecida: {strategy}")


def get_recebimento_provider(
    session: AsyncSession = Depends(get_app_db_session)
) -> RecebimentoProviderInterface:
    """Fornece o provider de persistência do recebimento no banco local."""
    return RecebimentoSqlalchemyProvider(session=session)


# --- Congelação (RF024) ---
from .providers.interfaces.congelacao_provider_interface import CongelacaoProviderInterface
from .providers.implementations.congelacao_sqlalchemy_provider import CongelacaoSqlalchemyProvider


def get_congelacao_provider(
    session: AsyncSession = Depends(get_app_db_session)
) -> CongelacaoProviderInterface:
    """Fornece o provider de persistência da congelação no banco local."""
    return CongelacaoSqlalchemyProvider(session=session)


# --- Consulta e histórico (RF018) ---
from .providers.interfaces.consulta_provider_interface import ConsultaProviderInterface
from .providers.implementations.consulta_sqlalchemy_provider import ConsultaSqlalchemyProvider


def get_consulta_provider(
    session: AsyncSession = Depends(get_app_db_session)
) -> ConsultaProviderInterface:
    """Fornece o provider de leitura da consulta no banco local."""
    return ConsultaSqlalchemyProvider(session=session)


# --- Rejeitadas e não conformidades (UC013) ---
from .providers.interfaces.nao_conformidade_provider_interface import NaoConformidadeProviderInterface
from .providers.implementations.nao_conformidade_sqlalchemy_provider import NaoConformidadeSqlalchemyProvider


def get_nao_conformidade_provider(
    session: AsyncSession = Depends(get_app_db_session)
) -> NaoConformidadeProviderInterface:
    """Fornece o provider de leitura das não conformidades no banco local."""
    return NaoConformidadeSqlalchemyProvider(session=session)


# --- Administração: usuários, perfis e escala (RF002) ---
from .providers.interfaces.administracao_provider_interface import AdministracaoProviderInterface
from .providers.implementations.administracao_sqlalchemy_provider import AdministracaoSqlalchemyProvider


def get_administracao_provider(
    session: AsyncSession = Depends(get_app_db_session)
) -> AdministracaoProviderInterface:
    """Fornece o provider de usuários, perfis e escala no banco local."""
    return AdministracaoSqlalchemyProvider(session=session)


# --- Indicadores e urgências (RF019, RF020, RF030) ---
from .providers.interfaces.indicadores_provider_interface import IndicadoresProviderInterface
from .providers.implementations.indicadores_sqlalchemy_provider import IndicadoresSqlalchemyProvider


def get_indicadores_provider(
    session: AsyncSession = Depends(get_app_db_session)
) -> IndicadoresProviderInterface:
    """Fornece o provider de leitura dos indicadores no banco local."""
    return IndicadoresSqlalchemyProvider(session=session)


# --- Estorno do recebimento e cancelamento do exame (UC004, UC010) ---
from .providers.interfaces.estorno_cancelamento_provider_interface import EstornoCancelamentoProviderInterface
from .providers.implementations.estorno_cancelamento_sqlalchemy_provider import EstornoCancelamentoSqlalchemyProvider


def get_estorno_cancelamento_provider(
    session: AsyncSession = Depends(get_app_db_session)
) -> EstornoCancelamentoProviderInterface:
    """Fornece o provider do estorno e do cancelamento no banco local."""
    return EstornoCancelamentoSqlalchemyProvider(session=session)


# --- Imuno-histoquímica (RF013, UC017) ---
from .providers.interfaces.ihq_provider_interface import IhqProviderInterface
from .providers.implementations.ihq_sqlalchemy_provider import IhqSqlalchemyProvider


def get_ihq_provider(
    session: AsyncSession = Depends(get_app_db_session)
) -> IhqProviderInterface:
    """Fornece o provider da rotina técnica de IHQ no banco local."""
    return IhqSqlalchemyProvider(session=session)


# --- Microscopia, laudos e complementos (RF013-RF029, UC018) ---
from .providers.interfaces.microscopia_provider_interface import MicroscopiaProviderInterface
from .providers.implementations.microscopia_sqlalchemy_provider import MicroscopiaSqlalchemyProvider


def get_microscopia_provider(
    session: AsyncSession = Depends(get_app_db_session)
) -> MicroscopiaProviderInterface:
    """Fornece o provider da Microscopia, laudos e complementos no banco local."""
    return MicroscopiaSqlalchemyProvider(session=session)
