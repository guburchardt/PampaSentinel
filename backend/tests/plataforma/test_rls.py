"""CA-3 no Postgres do compose, com a role da aplicação (nunca o superusuário)."""

import asyncio
from collections.abc import Awaitable, Callable, Iterator
from typing import Any, LiteralString

import psycopg
import pytest
from plataforma.banco import conectar
from psycopg_pool import AsyncConnectionPool

from app.plataforma.config import Config
from app.plataforma.db import criar_pool, transacao

ORG_A = "00000000-0000-4000-8000-00000000000a"
ORG_B = "00000000-0000-4000-8000-00000000000b"
ORG_C = "00000000-0000-4000-8000-00000000000c"
CONTAR: LiteralString = "SELECT count(*) FROM dados.sonda_rls"
INSERIR: LiteralString = "INSERT INTO dados.sonda_rls (organizacao_id, rotulo) VALUES (%s, 'novo')"
Pool = AsyncConnectionPool[psycopg.AsyncConnection]


@pytest.fixture
def banco(banco_migrado: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Três linhas de A e duas de B, carregadas pelo superusuário."""
    monkeypatch.setenv("DB_NOME", banco_migrado)
    with conectar(banco_migrado) as admin:
        admin.execute("TRUNCATE dados.sonda_rls")
        for organizacao in [ORG_A] * 3 + [ORG_B] * 2:
            admin.execute(INSERIR, (organizacao,))
    yield banco_migrado


def _com_pool(banco: str, caso: Callable[[Pool], Awaitable[Any]]) -> Any:
    """Roda o caso num pool de uma conexão só, para a segunda transação reaproveitar a primeira."""

    async def rodar() -> Any:
        async with criar_pool(Config(), maximo=1) as pool:
            return await caso(pool)

    return asyncio.run(rodar())


def _como(pool: Pool, organizacao: str | None) -> Any:
    return transacao(pool, usuario_id="sub-1", organizacao_id=organizacao, papeis=["operador"])


async def _valor(conexao: psycopg.AsyncConnection, consulta: LiteralString, *parametros: str) -> Any:
    linha = await (await conexao.execute(consulta, parametros)).fetchone()
    assert linha
    return linha[0]


@pytest.mark.parametrize(("organizacao", "linhas"), [(ORG_A, 3), (ORG_B, 2), (ORG_C, 0), (None, 0), ("", 0)])
def test_cada_organizacao_ve_so_as_suas_linhas(banco: str, organizacao: str | None, linhas: int) -> None:
    async def caso(pool: Pool) -> Any:
        async with _como(pool, organizacao) as conexao:
            return await _valor(conexao, CONTAR)

    assert _com_pool(banco, caso) == linhas


def test_sem_contexto_nao_ve_nada_nem_numa_conexao_nova(banco: str) -> None:
    with conectar(banco, "pampa_app") as conexao:
        assert conexao.execute(CONTAR).fetchone() == (0,)


def test_contexto_nao_sobra_na_conexao_do_pool(banco: str) -> None:
    async def caso(pool: Pool) -> None:
        async with _como(pool, ORG_A) as conexao:
            primeira = await _valor(conexao, "SELECT pg_backend_pid()")
            assert await _valor(conexao, CONTAR) == 3
        async with pool.connection() as conexao:
            assert await _valor(conexao, "SELECT pg_backend_pid()") == primeira
            assert await _valor(conexao, CONTAR) == 0
            assert await _valor(conexao, "SELECT current_setting('app.usuario_id')") == ""

    _com_pool(banco, caso)


def test_transacao_define_usuario_organizacao_e_papeis(banco: str) -> None:
    async def caso(pool: Pool) -> Any:
        papeis = ["operador", "admin"]
        async with transacao(pool, usuario_id="sub'1", organizacao_id=ORG_A, papeis=papeis) as conexao:
            return [
                await _valor(conexao, "SELECT current_setting(%s)", nome)
                for nome in ("app.usuario_id", "app.organizacao_id", "app.papel")
            ]

    assert _com_pool(banco, caso) == ["sub'1", ORG_A, "admin,operador"]


def test_organizacao_malformada_da_erro_e_nenhuma_linha(banco: str) -> None:
    async def caso(pool: Pool) -> None:
        async with _como(pool, "nao-e-uuid") as conexao:
            await conexao.execute(CONTAR)

    with pytest.raises(psycopg.errors.InvalidTextRepresentation):
        _com_pool(banco, caso)


def test_filtrar_por_outra_organizacao_nao_fura(banco: str) -> None:
    async def caso(pool: Pool) -> Any:
        async with _como(pool, ORG_A) as conexao:
            alterar = "UPDATE dados.sonda_rls SET rotulo = 'x' WHERE organizacao_id = %s"
            apagar = "DELETE FROM dados.sonda_rls WHERE organizacao_id = %s"
            return [
                await _valor(
                    conexao, "SELECT count(*) FROM dados.sonda_rls WHERE organizacao_id = %s", ORG_B
                ),
                (await conexao.execute(alterar, (ORG_B,))).rowcount,
                (await conexao.execute(apagar, (ORG_B,))).rowcount,
            ]

    assert _com_pool(banco, caso) == [0, 0, 0]


def test_insere_na_propria_organizacao(banco: str) -> None:
    async def caso(pool: Pool) -> Any:
        async with _como(pool, ORG_A) as conexao:
            inseridas = (await conexao.execute(INSERIR, (ORG_A,))).rowcount
        async with _como(pool, ORG_A) as conexao:
            return inseridas, await _valor(conexao, CONTAR)

    assert _com_pool(banco, caso) == (1, 4)


@pytest.mark.parametrize(
    ("comando", "parametros"),
    [
        (INSERIR, (ORG_B,)),
        ("UPDATE dados.sonda_rls SET organizacao_id = %s", (ORG_B,)),
    ],
    ids=["inserir", "mover"],
)
def test_escrever_em_outra_organizacao_viola_a_politica(
    banco: str, comando: LiteralString, parametros: tuple[str]
) -> None:
    async def caso(pool: Pool) -> None:
        async with _como(pool, ORG_A) as conexao:
            await conexao.execute(comando, parametros)

    with pytest.raises(psycopg.errors.InsufficientPrivilege, match="violates row-level security policy"):
        _com_pool(banco, caso)


def test_erro_dentro_da_transacao_desfaz_a_escrita(banco: str) -> None:
    async def caso(pool: Pool) -> Any:
        with pytest.raises(RuntimeError):
            async with _como(pool, ORG_A) as conexao:
                await conexao.execute(INSERIR, (ORG_A,))
                raise RuntimeError
        async with _como(pool, ORG_A) as conexao:
            return await _valor(conexao, CONTAR)

    assert _com_pool(banco, caso) == 3


@pytest.mark.parametrize(
    "comando",
    [
        "ALTER TABLE dados.sonda_rls DISABLE ROW LEVEL SECURITY",
        "DROP POLICY sonda_rls_por_organizacao ON dados.sonda_rls",
        "SET row_security = off; SELECT * FROM dados.sonda_rls",
        "SET ROLE dados_dono",
        "TRUNCATE dados.sonda_rls",
    ],
)
def test_aplicacao_nao_desliga_nem_contorna_a_politica(banco: str, comando: LiteralString) -> None:
    with conectar(banco, "pampa_app") as conexao, pytest.raises(psycopg.errors.InsufficientPrivilege):
        conexao.execute(comando)


def test_a_politica_vale_ate_para_o_dono_da_tabela(banco: str) -> None:
    with conectar(banco) as conexao:
        dono = conexao.execute(
            "SELECT tableowner, rowsecurity FROM pg_tables WHERE tablename = 'sonda_rls'"
        ).fetchone()
        conexao.execute("SET ROLE dados_dono")

        assert dono == ("dados_dono", True)
        assert conexao.execute(CONTAR).fetchone() == (0,)
