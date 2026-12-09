"""CA-2 no Postgres do compose: o que a migração cria, repetição, reversão e morte no meio."""

import importlib.util
import subprocess
import sys
import threading
import time
import uuid
from typing import LiteralString

import psycopg
import pytest
from plataforma.banco import (
    BACKEND,
    ambiente_do,
    banco_descartavel,
    chave_da_trava,
    conectar,
    fotografar,
    migrar,
)
from psycopg import sql

SCHEMAS = ["alertas", "assistente", "conhecimento", "dados", "ingestao"]
COMANDO = [sys.executable, "-m", "alembic", "upgrade", "head"]
TRAVA_DO_TESTE = 424242
# segura a migração dentro da 0002, depois de todo o DDL da 0001
GATILHO = f"""
CREATE FUNCTION public.esperar_no_meio() RETURNS event_trigger LANGUAGE plpgsql AS $f$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_event_trigger_ddl_commands() WHERE object_identity = 'dados.sonda_rls')
  THEN PERFORM pg_advisory_xact_lock({TRAVA_DO_TESTE});
  END IF;
END $f$;
CREATE EVENT TRIGGER esperar_no_meio ON ddl_command_end EXECUTE FUNCTION public.esperar_no_meio();
"""


def _um(banco: str, consulta: str) -> object:
    with conectar(banco) as conexao:
        linha = conexao.execute(consulta).fetchone()
    assert linha
    return linha[0]


def test_extensoes_e_um_schema_por_contexto_com_dono_proprio(banco_migrado: str) -> None:
    with conectar(banco_migrado) as conexao:
        extensoes = conexao.execute(
            "SELECT extname FROM pg_extension WHERE extname IN ('postgis','vector') ORDER BY 1"
        ).fetchall()
        donos = conexao.execute(
            "SELECT n.nspname, r.rolname, r.rolcanlogin FROM pg_namespace n"
            " JOIN pg_roles r ON r.oid = n.nspowner WHERE n.nspname = ANY(%s) ORDER BY 1",
            (SCHEMAS,),
        ).fetchall()

    assert extensoes == [("postgis",), ("vector",)]
    assert donos == [(schema, f"{schema}_dono", False) for schema in SCHEMAS]


def test_aplicacao_nao_e_dona_nem_tem_poder(banco_migrado: str) -> None:
    flags = (
        "SELECT concat(rolsuper, rolbypassrls, rolcreatedb, rolcreaterole) FROM pg_roles"
        " WHERE rolname = 'pampa_app'"
    )
    posses = (
        "SELECT (SELECT count(*) FROM pg_class WHERE relowner = 'pampa_app'::regrole)"
        " + (SELECT count(*) FROM pg_namespace WHERE nspowner = 'pampa_app'::regrole)"
    )

    assert _um(banco_migrado, flags) == "ffff"
    assert _um(banco_migrado, posses) == 0


def test_aplicacao_nao_cria_tabela(banco_migrado: str) -> None:
    with conectar(banco_migrado, "pampa_app") as conexao:
        for schema in [*SCHEMAS, "public"]:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conexao.execute(f"CREATE TABLE {schema}.x (id int)")


def test_dono_de_um_contexto_nao_le_outro(banco_migrado: str) -> None:
    with conectar(banco_migrado) as conexao:
        conexao.execute("SET ROLE ingestao_dono")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conexao.execute("SELECT 1 FROM dados.sonda_rls")


def test_repetir_nao_muda_nada_e_a_reversao_volta_ao_mesmo_schema() -> None:
    with banco_descartavel() as banco:
        vazio = fotografar(banco)
        migrar(banco)
        migrado = fotografar(banco)
        migrar(banco)
        assert fotografar(banco) == migrado
        assert _um(banco, "SELECT count(*) FROM alembic_version") == 1

        migrar(banco, "base")
        sem_a_tabela_de_versao = [linha for linha in fotografar(banco) if "alembic" not in linha[1]]
        assert sem_a_tabela_de_versao == vazio

        migrar(banco)
        assert fotografar(banco) == migrado


def _esperando_trava(banco: str) -> bool:
    consulta = f"SELECT count(*) FROM pg_stat_activity WHERE datname = '{banco}' AND wait_event_type = 'Lock'"
    return _um(banco, consulta) != 0


def _matar_quando_travar(banco: str) -> None:
    processo = subprocess.Popen(COMANDO, cwd=BACKEND, env=ambiente_do(banco))
    try:
        limite = time.monotonic() + 20
        while not _esperando_trava(banco):
            assert processo.poll() is None and time.monotonic() < limite, "a migração não esperou"
            time.sleep(0.1)
    finally:
        processo.kill()
        processo.wait()


@pytest.mark.parametrize("trava", ["da_migracao", "no_meio_do_ddl"])
def test_migracao_morta_nao_deixa_metade_e_roda_de_novo(banco_migrado: str, trava: str) -> None:
    with banco_descartavel() as banco:
        if trava == "no_meio_do_ddl":
            with conectar(banco) as conexao:
                conexao.execute(GATILHO)
        antes = fotografar(banco)
        chave = chave_da_trava() if trava == "da_migracao" else TRAVA_DO_TESTE
        with conectar(banco) as guarda:
            guarda.execute("SELECT pg_advisory_lock(%s)", (chave,))
            _matar_quando_travar(banco)
        with conectar(banco) as conexao:
            # o servidor só nota o cliente morto depois de sair da espera
            conexao.execute(
                "SELECT pg_terminate_backend(pid, 5000) FROM pg_stat_activity"
                " WHERE datname = current_database() AND pid <> pg_backend_pid()"
            )
        assert [linha for linha in fotografar(banco) if "alembic" not in linha[1]] == antes
        if trava == "no_meio_do_ddl":
            with conectar(banco) as conexao:
                conexao.execute("DROP EVENT TRIGGER esperar_no_meio")
                conexao.execute("DROP FUNCTION public.esperar_no_meio()")

        subprocess.run(COMANDO, cwd=BACKEND, env=ambiente_do(banco), check=True, timeout=60)

        assert fotografar(banco) == fotografar(banco_migrado)


def _revisao_base() -> object:
    caminho = BACKEND / "migrations" / "versions" / "0001_base.py"
    especificacao = importlib.util.spec_from_file_location("revisao_base", caminho)
    assert especificacao and especificacao.loader
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def test_duas_migracoes_criando_a_mesma_role_ao_mesmo_tempo(banco_migrado: str) -> None:
    criar_role = _revisao_base()._criar_role  # type: ignore[attr-defined]
    nome = f"pampa_teste_{uuid.uuid4().hex[:8]}"
    falhas: list[Exception] = []
    with conectar(banco_migrado) as primeira, conectar(banco_migrado) as segunda:

        def concorrer() -> None:
            try:
                criar_role(segunda, nome, sql.SQL("NOLOGIN"))
            except Exception as erro:
                falhas.append(erro)

        try:
            with primeira.transaction():
                criar_role(primeira, nome, sql.SQL("NOLOGIN"))
                disputa = threading.Thread(target=concorrer)
                disputa.start()
                limite = time.monotonic() + 10
                while not _esperando_trava(banco_migrado):
                    assert time.monotonic() < limite, "a segunda criação não esperou"
                    time.sleep(0.05)
            disputa.join(timeout=10)
            assert not disputa.is_alive() and falhas == []
        finally:
            primeira.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(nome)))


@pytest.mark.parametrize(
    ("estragar", "consertar"),
    [
        ("ALTER ROLE pampa_app BYPASSRLS", "ALTER ROLE pampa_app NOBYPASSRLS"),
        ("GRANT dados_dono TO pampa_app", "REVOKE dados_dono FROM pampa_app"),
    ],
    ids=["bypassrls", "membro_do_dono"],
)
def test_migracao_nao_aceita_calada_role_da_aplicacao_que_fura_a_politica(
    estragar: LiteralString, consertar: LiteralString
) -> None:
    """SEG-R1-A2-1: role pré-existente com poder a mais não passa calada pela migração."""
    with banco_descartavel() as banco, conectar("postgres") as servidor:
        servidor.execute(estragar)
        try:
            try:
                migrar(banco)
            except (Exception, SystemExit):
                return  # a migração recusou a role: correto
            fura = _um(
                banco,
                """
                SELECT r.rolsuper OR r.rolbypassrls OR EXISTS (
                  SELECT 1 FROM pg_auth_members m JOIN pg_roles d ON d.oid = m.roleid
                   WHERE m.member = r.oid AND d.rolname LIKE '%\\_dono')
                  FROM pg_roles r WHERE r.rolname = 'pampa_app'
                """,
            )
            assert fura is False, "migração saiu com sucesso e pampa_app continua furando o RLS"
        finally:
            servidor.execute(consertar)


@pytest.mark.parametrize(
    ("estragar", "consertar"),
    [
        ("GRANT pg_read_all_data TO pampa_app", "REVOKE pg_read_all_data FROM pampa_app"),
        ("GRANT dados_dono TO pampa_teste_ponte; GRANT pampa_teste_ponte TO pampa_app", ""),
    ],
    ids=["role_do_sistema", "dono_por_tabela_no_meio"],
)
def test_migracao_falha_se_nao_consegue_rebaixar_e_nao_deixa_metade(
    banco_migrado: str, estragar: LiteralString, consertar: LiteralString
) -> None:
    with banco_descartavel() as banco, conectar("postgres") as servidor:
        servidor.execute("CREATE ROLE pampa_teste_ponte NOLOGIN")
        try:
            servidor.execute(estragar)
            antes = fotografar(banco)
            with pytest.raises(RuntimeError, match="pampa_app continua com poder a mais"):
                migrar(banco)
            assert [linha for linha in fotografar(banco) if "alembic" not in linha[1]] == antes
        finally:
            if consertar:
                servidor.execute(consertar)
            servidor.execute("DROP ROLE pampa_teste_ponte")


def test_migracao_rebaixa_a_role_e_segue(banco_migrado: str) -> None:
    with banco_descartavel() as banco, conectar("postgres") as servidor:
        servidor.execute("ALTER ROLE pampa_app SUPERUSER CREATEDB CREATEROLE BYPASSRLS")
        try:
            servidor.execute("GRANT dados_dono, ingestao_dono TO pampa_app")
            migrar(banco)
            sobrou = _um(
                banco,
                "SELECT concat(rolsuper, rolcreatedb, rolcreaterole, rolbypassrls, rolcanlogin,"
                " (SELECT count(*) FROM pg_auth_members WHERE member = r.oid))"
                " FROM pg_roles r WHERE rolname = 'pampa_app'",
            )
            assert sobrou == "fffft0"
        finally:
            servidor.execute("ALTER ROLE pampa_app NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS")
            servidor.execute("REVOKE dados_dono, ingestao_dono FROM pampa_app")
