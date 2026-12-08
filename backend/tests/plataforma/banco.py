"""Banco descartável por execução, no Postgres do compose."""

import os
import re
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import psycopg
import pytest
from alembic import command
from alembic.config import Config as ConfigDoAlembic
from psycopg import sql

from app.plataforma.config import Config

BACKEND = Path(__file__).resolve().parents[2]
SEM_INFRA = (
    "Postgres do compose fora do ar. Na raiz do repo: "
    "docker compose --env-file .env -f infra/compose.yml up -d --wait --wait-timeout 180"
)
FOTO = """
SELECT 'schema', nspname, pg_get_userbyid(nspowner), nspacl::text FROM pg_namespace
 WHERE nspname !~ '^pg_' AND nspname <> 'information_schema'
UNION ALL SELECT 'extensao', extname, extversion, '' FROM pg_extension
UNION ALL SELECT 'relacao', n.nspname || '.' || c.relname, pg_get_userbyid(c.relowner),
       concat(c.relkind, c.relrowsecurity, c.relforcerowsecurity, c.relacl::text)
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
 WHERE n.nspname IN ('public','ingestao','dados','alertas','conhecimento','assistente')
UNION ALL SELECT 'politica', tablename, policyname, concat(roles::text, cmd, qual, with_check)
  FROM pg_policies
UNION ALL SELECT 'privilegio_padrao', n.nspname, pg_get_userbyid(d.defaclrole),
       concat(d.defaclobjtype, d.defaclacl::text)
  FROM pg_default_acl d JOIN pg_namespace n ON n.oid = d.defaclnamespace
ORDER BY 1, 2, 3, 4
"""


def conectar(banco: str, usuario: str = "pampa_admin") -> psycopg.Connection:
    config = Config()
    senha = config.db_admin_senha if usuario == "pampa_admin" else config.db_app_senha
    return psycopg.connect(
        host=config.db_host,
        port=config.db_porta,
        dbname=banco,
        user=usuario,
        password=senha.get_secret_value(),
        autocommit=True,
        connect_timeout=5,
    )


@contextmanager
def banco_descartavel() -> Iterator[str]:
    nome = f"pampasentinel_teste_{uuid.uuid4().hex[:8]}"
    try:
        servidor = conectar("postgres")
    except psycopg.OperationalError:
        pytest.exit(SEM_INFRA, returncode=1)
    with servidor:
        servidor.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(nome)))
        try:
            yield nome
        finally:
            servidor.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(nome)))


def ambiente_do(banco: str) -> dict[str, str]:
    return {**os.environ, "DB_NOME": banco}


def migrar(banco: str, alvo: str = "head") -> None:
    """Alembic dentro do processo, sem trocar o log de quem chama."""
    config = ConfigDoAlembic(str(BACKEND / "alembic.ini"))
    config.attributes["configure_logger"] = False
    with pytest.MonkeyPatch.context() as ambiente:
        ambiente.setenv("DB_NOME", banco)
        passo = command.downgrade if alvo == "base" else command.upgrade
        passo(config, alvo)


def fotografar(banco: str) -> list[tuple[Any, ...]]:
    with conectar(banco) as conexao:
        return conexao.execute(FOTO).fetchall()


def chave_da_trava() -> int:
    texto = (BACKEND / "migrations" / "env.py").read_text()
    achado = re.search(r"pg_advisory_xact_lock\((\d+)\)", texto)
    assert achado, "env.py sem a trava com chave literal"
    return int(achado.group(1))
