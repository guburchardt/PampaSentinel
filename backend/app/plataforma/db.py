"""Pool da aplicação e a transação com o contexto de RLS. Todo acesso a tabela com RLS passa por aqui."""

from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager

from psycopg import AsyncConnection
from psycopg_pool import AsyncConnectionPool

from app.plataforma.config import Config

USUARIO_DA_APLICACAO = "pampa_app"


def criar_pool(config: Config, maximo: int = 10) -> AsyncConnectionPool[AsyncConnection]:
    """Pool fechado; quem cria abre e fecha (`async with`)."""
    return AsyncConnectionPool(
        kwargs={
            "host": config.db_host,
            "port": config.db_porta,
            "dbname": config.db_nome,
            "user": USUARIO_DA_APLICACAO,
            "password": config.db_app_senha.get_secret_value(),
        },
        min_size=1,
        max_size=maximo,
        open=False,
    )


@asynccontextmanager
async def transacao(
    pool: AsyncConnectionPool[AsyncConnection],
    *,
    usuario_id: str,
    organizacao_id: str | None,
    papeis: Sequence[str],
) -> AsyncIterator[AsyncConnection]:
    """Transação que só enxerga as linhas da organização; sem organização, nenhuma.

    As variáveis valem até o fim da transação: a conexão volta limpa para o pool.
    """
    async with pool.connection() as conexao, conexao.transaction():
        await conexao.execute(
            "SELECT set_config('app.usuario_id', %s, true),"
            " set_config('app.organizacao_id', %s, true),"
            " set_config('app.papel', %s, true)",
            (usuario_id, organizacao_id or "", ",".join(sorted(papeis))),
        )
        yield conexao
