"""Tabela-sonda com RLS por organização: prova o isolamento antes de existir dado de negócio."""

from alembic import op

revision = "0002_dados_sonda_rls"
down_revision = "0001_base"
branch_labels = None
depends_on = None

# nullif: numa conexão reutilizada a variável volta como texto vazio, e ''::uuid daria erro
DA_ORGANIZACAO = "organizacao_id = nullif(current_setting('app.organizacao_id', true), '')::uuid"


def upgrade() -> None:
    # a tabela nasce com o dono do contexto, e os privilégios padrão dele valem
    op.execute("SET ROLE dados_dono")
    op.execute(
        """
        CREATE TABLE dados.sonda_rls (
          id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
          organizacao_id uuid NOT NULL,
          rotulo         text NOT NULL
        )
        """
    )
    op.execute("ALTER TABLE dados.sonda_rls ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE dados.sonda_rls FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY sonda_rls_por_organizacao ON dados.sonda_rls FOR ALL "
        f"USING ({DA_ORGANIZACAO}) WITH CHECK ({DA_ORGANIZACAO})"
    )
    op.execute("RESET ROLE")


def downgrade() -> None:
    op.execute("DROP POLICY sonda_rls_por_organizacao ON dados.sonda_rls")
    op.execute("DROP TABLE dados.sonda_rls")
