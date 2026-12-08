#!/usr/bin/env bash
# Aceitação CA-3 — RLS por organização na tabela-sonda

source "$(dirname "$0")/_lib.sh"

TEST_DB="pampasentinel_qa_ca3_teste"
ORG_A="00000000-0000-4000-8000-00000000000a"
ORG_B="00000000-0000-4000-8000-00000000000b"
ORG_C="00000000-0000-4000-8000-00000000000c"

cleanup() {
  if [[ -f "$COMPOSE_FILE" ]]; then
    dc exec -T postgres psql -U pampa_admin -d postgres -c "DROP DATABASE IF EXISTS $TEST_DB WITH (FORCE);" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

require_cmd CA3-EX1 docker
require_cmd CA3-EX1 uv
require_file CA3-EX1 "$COMPOSE_FILE"
require_dir CA3-EX1 "$ROOT_DIR/backend"
load_env CA3-EX1

if ! dc ps --format '{{.Service}} {{.Health}}' | grep -qx 'postgres healthy'; then
  dc_env up -d --wait --wait-timeout 180 postgres >/dev/null || fail CA3-EX1 "postgres não subiu"
fi

dc exec -T postgres psql -U pampa_admin -d postgres -v ON_ERROR_STOP=1 -c "DROP DATABASE IF EXISTS $TEST_DB WITH (FORCE);" >/dev/null
dc exec -T postgres psql -U pampa_admin -d postgres -v ON_ERROR_STOP=1 -c "CREATE DATABASE $TEST_DB;" >/dev/null
(cd "$ROOT_DIR/backend" && DB_NOME="$TEST_DB" uv run alembic upgrade head) >/dev/null || fail CA3-EX1 "migração falhou no banco de teste"

# Carrega fixture via pampa_admin: 3 de A e 2 de B
pg_exec "$TEST_DB" "
INSERT INTO dados.sonda_rls (organizacao_id, rotulo) VALUES
  ('$ORG_A', 'a1'), ('$ORG_A', 'a2'), ('$ORG_A', 'a3'),
  ('$ORG_B', 'b1'), ('$ORG_B', 'b2');
" >/dev/null || fail CA3-EX1 "falha ao inserir carga fixture em dados.sonda_rls"

app_psql() {
  local sql="$1"
  printf '%s\n' "$sql" | dc exec -T -e PGPASSWORD="${DB_APP_SENHA:-}" postgres psql -U pampa_app -d "$TEST_DB" -v ON_ERROR_STOP=1 -qAt
}

# CA3-EX1: org A -> 3, org B -> 2, org C -> 0
C_A="$(app_psql "BEGIN; SET LOCAL app.organizacao_id = '$ORG_A'; SELECT count(*) FROM dados.sonda_rls; COMMIT;" | tail -n1)"
[[ "$C_A" == "3" ]] || fail CA3-EX1 "org A retornou '$C_A' linhas (esperado 3)"

C_B="$(app_psql "BEGIN; SET LOCAL app.organizacao_id = '$ORG_B'; SELECT count(*) FROM dados.sonda_rls; COMMIT;" | tail -n1)"
[[ "$C_B" == "2" ]] || fail CA3-EX1 "org B retornou '$C_B' linhas (esperado 2)"

C_C="$(app_psql "BEGIN; SET LOCAL app.organizacao_id = '$ORG_C'; SELECT count(*) FROM dados.sonda_rls; COMMIT;" | tail -n1)"
[[ "$C_C" == "0" ]] || fail CA3-EX1 "org C retornou '$C_C' linhas (esperado 0)"
pass CA3-EX1 "leitura filtrada por RLS (A=3, B=2, C=0)"

# CA3-EX2: sem SET LOCAL -> 0 linhas
C_EMPTY="$(app_psql "BEGIN; SELECT count(*) FROM dados.sonda_rls; COMMIT;" | tail -n1)"
[[ "$C_EMPTY" == "0" ]] || fail CA3-EX2 "sem SET LOCAL retornou '$C_EMPTY' (esperado 0)"
pass CA3-EX2 "sem SET LOCAL retorna 0 linhas"

# CA3-EX3: pampa_app não consegue desligar RLS
if app_psql "ALTER TABLE dados.sonda_rls DISABLE ROW LEVEL SECURITY;" >/dev/null 2>&1; then
  fail CA3-EX3 "pampa_app conseguiu DISABLE ROW LEVEL SECURITY"
fi
if app_psql "BEGIN; SET row_security = off; SELECT count(*) FROM dados.sonda_rls; COMMIT;" >/dev/null 2>&1; then
  fail CA3-EX3 "pampa_app conseguiu ler com SET row_security = off"
fi
pass CA3-EX3 "pampa_app bloqueada ao tentar desabilitar RLS"

# CA3-ADV1: vazamento pelo pool com 1 conexão (via app.plataforma.db.criar_pool e transacao)
(cd "$ROOT_DIR/backend" && DB_NOME="$TEST_DB" uv run python -c "
import asyncio
from app.plataforma.config import Config
from app.plataforma.db import criar_pool, transacao

async def main():
    pool = criar_pool(Config(), maximo=1)
    async with pool:
        async with transacao(pool, usuario_id='u1', organizacao_id='$ORG_A', papeis=['operador']) as c1:
            pid1 = (await (await c1.execute('SELECT pg_backend_pid()')).fetchone())[0]
            n1 = (await (await c1.execute('SELECT count(*) FROM dados.sonda_rls')).fetchone())[0]
            assert n1 == 3, f'esperado 3 na tx1, veio {n1}'
        async with transacao(pool, usuario_id='u2', organizacao_id=None, papeis=[]) as c2:
            pid2 = (await (await c2.execute('SELECT pg_backend_pid()')).fetchone())[0]
            assert pid1 == pid2, f'pool não reutilizou conexão: {pid1} != {pid2}'
            n2 = (await (await c2.execute('SELECT count(*) FROM dados.sonda_rls')).fetchone())[0]
            assert n2 == 0, f'vazamento no pool: esperado 0 na tx2 sem org, veio {n2}'

asyncio.run(main())
") || fail CA3-ADV1 "teste de vazamento com pool de 1 conexão falhou"
pass CA3-ADV1 "sem vazamento de contexto ao reutilizar conexão no pool"

# CA3-ADV2: org vazia ou malformada não vaza (nunca > 0)
C_BLANK="$(app_psql "BEGIN; SET LOCAL app.organizacao_id = ''; SELECT count(*) FROM dados.sonda_rls; COMMIT;" | tail -n1)"
[[ "$C_BLANK" == "0" ]] || fail CA3-ADV2 "org vazia retornou '$C_BLANK' (esperado 0)"

if OUT_BAD="$(app_psql "BEGIN; SET LOCAL app.organizacao_id = 'nao-e-uuid'; SELECT count(*) FROM dados.sonda_rls; COMMIT;" 2>&1)"; then
  LAST_BAD="$(printf '%s\n' "$OUT_BAD" | tail -n1)"
  [[ "$LAST_BAD" == "0" ]] || fail CA3-ADV2 "org malformada retornou '$LAST_BAD' (esperado 0 ou erro)"
fi
pass CA3-ADV2 "org vazia e malformada não vazam linhas"

# CA3-ADV3: filtro explícito por B estando com contexto de A -> 0
C_CROSS="$(app_psql "BEGIN; SET LOCAL app.organizacao_id = '$ORG_A'; SELECT count(*) FROM dados.sonda_rls WHERE organizacao_id = '$ORG_B'; COMMIT;" | tail -n1)"
[[ "$C_CROSS" == "0" ]] || fail CA3-ADV3 "filtro explícito por B no contexto A retornou '$C_CROSS' (esperado 0)"
pass CA3-ADV3 "filtro explícito por outra org não fura RLS"

# CA3-ADV4: escrita (WITH CHECK) — A insere A (OK); A tenta inserir B (erro de RLS policy)
app_psql "BEGIN; SET LOCAL app.organizacao_id = '$ORG_A'; INSERT INTO dados.sonda_rls (organizacao_id, rotulo) VALUES ('$ORG_A', 'ok-a'); COMMIT;" >/dev/null \
  || fail CA3-ADV4 "INSERT de linha de A no contexto de A falhou"

INS_B_OUT="$(app_psql "BEGIN; SET LOCAL app.organizacao_id = '$ORG_A'; INSERT INTO dados.sonda_rls (organizacao_id, rotulo) VALUES ('$ORG_B', 'invasao'); COMMIT;" 2>&1)" && {
  fail CA3-ADV4 "INSERT de linha de B no contexto de A teve sucesso"
}
if ! printf '%s' "$INS_B_OUT" | grep -q 'new row violates row-level security policy'; then
  fail CA3-ADV4 "erro esperado de RLS policy, obtido: $INS_B_OUT"
fi
pass CA3-ADV4 "WITH CHECK bloqueia escrita de outra organização com erro de RLS"
