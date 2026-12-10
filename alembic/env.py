from logging.config import fileConfig

from sqlalchemy import pool

from alembic import context

# Import load_dotenv to load environment variables
from dotenv import load_dotenv
import os
import asyncio
from sqlalchemy.ext.asyncio import async_engine_from_config

# Load environment variables
load_dotenv()

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
from src.resources.database import Base
from src.models.audit_log import AuditLog  # noqa: F401
from src.models.refresh_token import RefreshToken  # noqa: F401
from src.models.usuario_perfil import Perfil, Usuario, UsuarioPerfil  # noqa: F401
from src.models.ap_reception import (  # noqa: F401
    ApCaso,
    ApConferenciaRecebimento,
    ApDevolucao,
    ApExameIhq,
    ApHistoricoCaso,
    ApItemMaterial,
    ApNaoConformidade,
    ApSolicitacao,
)
from src.models.ap_caso_etapa import ApCasoEtapa  # noqa: F401
from src.models.ap_registro_macroscopia import ApRegistroMacroscopia  # noqa: F401
from src.models.ap_registro_diagnostico import ApRegistroDiagnostico  # noqa: F401
from src.models.ap_mascara_texto import ApMascaraTexto  # noqa: F401
from src.models.ap_ihq import (  # noqa: F401
    ApAnticorpo,
    ApLaboratorioExterno,
    ApRodadaIhq,
    ApRodadaIhqAnticorpo,
)
from src.models.ap_documento import ApDocumento  # noqa: F401
target_metadata = Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.

# Get the SQLite DSN from environment variables
sqlite_dsn = os.getenv("SQLITE_DSN") or os.getenv("APP_DB_URL") or "sqlite+aiosqlite:///data/app.db"

# Set the sqlalchemy.url in the config to the SQLite DSN
config.set_main_option("sqlalchemy.url", sqlite_dsn)


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection):
    context.configure(
        connection=connection, target_metadata=target_metadata
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """
    Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        future=True,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
