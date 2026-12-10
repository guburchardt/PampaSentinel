"""Extensões, roles, um schema por contexto e os privilégios da aplicação.

As roles são do cluster: criadas só se não existirem e mantidas no downgrade, porque outro banco do
mesmo cluster depende delas. A da aplicação, se já existia com poder a mais, é rebaixada ou a migração
falha (D16).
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
PODER_A_MAIS = (
    "SELECT rolsuper OR rolcreatedb OR rolcreaterole OR rolbypassrls FROM pg_roles WHERE rolname = %s"
)
MEMBRO_DE = (
    "SELECT DISTINCT d.rolname FROM pg_auth_members m JOIN pg_roles d ON d.oid = m.roleid"
    " JOIN pg_roles r ON r.oid = m.member WHERE r.rolname = %s ORDER BY 1"
)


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


def _poderes_a_mais(conexao: Connection) -> tuple[bool, list[str]]:
    atributos = conexao.execute(PODER_A_MAIS, (APLICACAO,)).fetchone()
    papeis = [linha[0] for linha in conexao.execute(MEMBRO_DE, (APLICACAO,))]
    return bool(atributos and atributos[0]), papeis


def _rebaixar_aplicacao(conexao: Connection) -> None:
    """Role que já existia no cluster não segue com poder que fure o RLS."""
    com_atributo, papeis = _poderes_a_mais(conexao)
    role = sql.Identifier(APLICACAO)
    # só altera o que está errado: duas migrações no mesmo cluster não disputam a linha da role à toa
    if com_atributo:
        rebaixar = sql.SQL("ALTER ROLE {} NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS")
        conexao.execute(rebaixar.format(role))
    for contexto in CONTEXTOS:
        if f"{contexto}_dono" in papeis:
            dono = sql.Identifier(f"{contexto}_dono")
            conexao.execute(sql.SQL("REVOKE {} FROM {}").format(dono, role))
    com_atributo, papeis = _poderes_a_mais(conexao)
    if com_atributo or papeis:
        raise RuntimeError(
            f"a role {APLICACAO} continua com poder a mais (atributo: {com_atributo}; membro de: "
            f"{', '.join(papeis) or 'nenhuma'}). Retire à mão e rode a migração de novo."
        )


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    conexao = op.get_bind().connection.dbapi_connection
    _criar_roles(conexao)
    _rebaixar_aplicacao(conexao)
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
