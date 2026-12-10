"""Migração do monólito, como pampa_admin. Roda à parte (`alembic upgrade head`), nunca no boot.

Todas as revisões pendentes entram numa transação só, atrás de uma trava: migração morta no meio não
deixa metade, e duas ao mesmo tempo se enfileiram.
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import URL, create_engine, pool

from app.plataforma.config import Config

config = context.config

# quem chama o Alembic de dentro de um processo desliga isto, para não perder o próprio log
if config.attributes.get("configure_logger", True) and config.config_file_name:
    fileConfig(config.config_file_name, disable_existing_loggers=False)


def _url() -> URL:
    ajustes = Config()
    senha = ajustes.db_admin_senha.get_secret_value()
    if not senha:
        raise SystemExit("DB_ADMIN_SENHA ausente ou vazia no .env da raiz")
    return URL.create(
        "postgresql+psycopg",
        username="pampa_admin",
        password=senha,
        host=ajustes.db_host,
        port=ajustes.db_porta,
        database=ajustes.db_nome,
    )


def _migrar() -> None:
    motor = create_engine(_url(), poolclass=pool.NullPool)
    with motor.connect() as conexao:
        context.configure(connection=conexao, transaction_per_migration=False)
        with context.begin_transaction():
            conexao.exec_driver_sql("SELECT pg_advisory_xact_lock(727274001)")
            context.run_migrations()


_migrar()
