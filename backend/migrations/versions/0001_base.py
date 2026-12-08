"""Extensões, roles, um schema por contexto e os privilégios da aplicação.

As roles são do cluster: criadas só se não existirem e mantidas no downgrade, porque outro banco do
mesmo cluster depende delas.
"""

from alembic import op
from psycopg import Connection, errors, sql

from app.plataforma.config import Config

revision = "0001_base"
down_revision = None
branch_labels = None
depends_on = None

CONTEXTOS = ("ingestao", "dados", "alertas", "conhecimento", "assistente")
APLICACAO = "pampa_app"


def _criar_role(conexao: Connection, nome: str, atributos: sql.Composable) -> None:
    # consulta antes: comando que falha vai para o log do Postgres, com o hash da senha junto
    if conexao.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (nome,)).fetchone():
        return
    # a trava do env.py é por banco; outra migração no mesmo cluster pode criar a role ao mesmo tempo
    try:
        with conexao.transaction():
            conexao.execute(sql.SQL("CREATE ROLE {} {}").format(sql.Identifier(nome), atributos))
    except (errors.DuplicateObject, errors.UniqueViolation):
        pass


def _criar_roles(conexao: Connection) -> None:
    for contexto in CONTEXTOS:
        _criar_role(conexao, f"{contexto}_dono", sql.SQL("NOLOGIN"))
    senha = Config().db_app_senha.get_secret_value()
    # cifrada aqui: a senha em claro nunca entra num comando
    cifrada = conexao.pgconn.encrypt_password(senha.encode(), APLICACAO.encode(), b"scram-sha-256")
    atributos = sql.SQL("LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD {}")
    _criar_role(conexao, APLICACAO, atributos.format(sql.Literal(cifrada.decode())))


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    _criar_roles(op.get_bind().connection.dbapi_connection)
    for contexto in CONTEXTOS:
        dono = f"{contexto}_dono"
        padrao = f"ALTER DEFAULT PRIVILEGES FOR ROLE {dono} IN SCHEMA {contexto} GRANT"
        op.execute(f"CREATE SCHEMA {contexto} AUTHORIZATION {dono}")
        op.execute(f"GRANT USAGE ON SCHEMA {contexto} TO {APLICACAO}")
        op.execute(f"{padrao} SELECT, INSERT, UPDATE, DELETE ON TABLES TO {APLICACAO}")
        op.execute(f"{padrao} USAGE, SELECT ON SEQUENCES TO {APLICACAO}")


def downgrade() -> None:
    for contexto in CONTEXTOS:
        # sem CASCADE: schema com objeto de revisão posterior não é apagado por engano
        op.execute(f"DROP SCHEMA {contexto}")
    op.execute("DROP EXTENSION vector")
    op.execute("DROP EXTENSION postgis")
