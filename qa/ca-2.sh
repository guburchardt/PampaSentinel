#!/usr/bin/env bash
# Aceitação CA-2 — Banco: extensões, schemas, roles e migração idempotente

source "$(dirname "$0")/_lib.sh"

TMP_DIR="$(mktemp -d)"
TEST_DB="pampasentinel_qa_ca2_teste"
KILL_DB="pampasentinel_qa_ca2_kill"
LOCK_PID=""
MIG_PID=""

cleanup() {
  if [[ -n "$MIG_PID" ]]; then
    kill -9 "$MIG_PID" 2>/dev/null || true
    wait "$MIG_PID" 2>/dev/null || true
  fi
  if [[ -n "$LOCK_PID" ]]; then
    kill "$LOCK_PID" 2>/dev/null || true
    wait "$LOCK_PID" 2>/dev/null || true
  fi
  if [[ -f "$COMPOSE_FILE" ]]; then
    dc exec -T postgres psql -U pampa_admin -d postgres -c "DROP DATABASE IF EXISTS $TEST_DB WITH (FORCE);" >/dev/null 2>&1 || true
    dc exec -T postgres psql -U pampa_admin -d postgres -c "DROP DATABASE IF EXISTS $KILL_DB WITH (FORCE);" >/dev/null 2>&1 || true
  fi
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT

require_cmd CA2-EX1 docker
require_cmd CA2-EX1 uv
require_cmd CA2-EX1 python3
require_file CA2-EX1 "$COMPOSE_FILE"
require_dir CA2-EX1 "$ROOT_DIR/backend"
require_file CA2-EX1 "$ROOT_DIR/backend/alembic.ini"
require_file CA2-EX1 "$ROOT_DIR/backend/migrations/env.py"
load_env CA2-EX1

if ! dc ps --format '{{.Service}} {{.Health}}' | grep -qx 'postgres healthy'; then
  dc_env up -d --wait --wait-timeout 180 postgres >/dev/null || fail CA2-EX1 "postgres não subiu"
fi

# Cria banco limpo para prova de primeira migração
dc exec -T postgres psql -U pampa_admin -d postgres -v ON_ERROR_STOP=1 -c "DROP DATABASE IF EXISTS $TEST_DB WITH (FORCE);" >/dev/null
dc exec -T postgres psql -U pampa_admin -d postgres -v ON_ERROR_STOP=1 -c "CREATE DATABASE $TEST_DB;" >/dev/null

# CA2-EX1: migração roda uma vez e instala postgis e vector
if ! (cd "$ROOT_DIR/backend" && DB_NOME="$TEST_DB" uv run alembic upgrade head); then
  fail CA2-EX1 "uv run alembic upgrade head falhou no banco limpo"
fi

EXTS="$(pg_exec "$TEST_DB" "SELECT extname FROM pg_extension WHERE extname IN ('postgis','vector') ORDER BY 1" | tr '\n' ' ')"
[[ "$EXTS" == "postgis vector " ]] || fail CA2-EX1 "extensões encontradas='$EXTS', esperado 'postgis vector '"
pass CA2-EX1 "migração inicial e extensões postgis + vector OK"

# CA2-EX2: 5 schemas, 5 roles donas distintas, sem USAGE cruzado
NSP_COUNT="$(pg_exec "$TEST_DB" "SELECT count(*) FROM pg_namespace WHERE nspname IN ('ingestao','dados','alertas','conhecimento','assistente')")"
[[ "$NSP_COUNT" == "5" ]] || fail CA2-EX2 "schemas encontrados=$NSP_COUNT, esperado 5"
OWN_COUNT="$(pg_exec "$TEST_DB" "SELECT count(DISTINCT nspowner) FROM pg_namespace WHERE nspname IN ('ingestao','dados','alertas','conhecimento','assistente')")"
[[ "$OWN_COUNT" == "5" ]] || fail CA2-EX2 "roles donas distintas=$OWN_COUNT, esperado 5"

if dc exec -T postgres psql -U pampa_admin -d "$TEST_DB" -v ON_ERROR_STOP=1 -c "BEGIN; SET LOCAL ROLE ingestao_dono; SELECT count(*) FROM dados.sonda_rls; COMMIT;" >/dev/null 2>&1; then
  fail CA2-EX2 "ingestao_dono conseguiu ler dados.sonda_rls (deveria falhar sem USAGE)"
fi
pass CA2-EX2 "5 schemas com 5 donos distintos e isolamento entre donos OK"

# CA2-EX3: pampa_app não é dona de tabelas/schemas, sem SUPERUSER e sem BYPASSRLS
TBL_OWN="$(pg_exec "$TEST_DB" "SELECT count(*) FROM pg_tables WHERE tableowner = 'pampa_app'")"
[[ "$TBL_OWN" == "0" ]] || fail CA2-EX3 "pampa_app é dona de $TBL_OWN tabelas (esperado 0)"
SCH_OWN="$(pg_exec "$TEST_DB" "SELECT count(*) FROM pg_namespace n JOIN pg_roles r ON r.oid = n.nspowner WHERE r.rolname = 'pampa_app'")"
[[ "$SCH_OWN" == "0" ]] || fail CA2-EX3 "pampa_app é dona de $SCH_OWN schemas (esperado 0)"
APP_FLAGS="$(pg_exec "$TEST_DB" "SELECT rolsuper || ',' || rolbypassrls FROM pg_roles WHERE rolname = 'pampa_app'")"
[[ "$APP_FLAGS" == "false,false" ]] || fail CA2-EX3 "flags de pampa_app='$APP_FLAGS', esperado 'false,false'"
pass CA2-EX3 "role pampa_app sem posse e sem SUPERUSER/BYPASSRLS"

dump_schema_filtrado() {
  local db="$1" dest="$2" exemplo="$3"
  dc exec -T postgres pg_dump -U pampa_admin -d "$db" --schema-only \
    | grep -vE '^\\(restrict|unrestrict) ' > "$dest"
  [[ -s "$dest" ]] || fail "$exemplo" "dump de schema de $db ficou vazio"
}

# CA2-EX4: segunda execução é no-op (pg_dump diff = 0 e mesma contagem em alembic_version)
dump_schema_filtrado "$TEST_DB" "$TMP_DIR/before.sql" CA2-EX4
VER_BEFORE="$(pg_exec "$TEST_DB" "SELECT count(*) FROM alembic_version")"

if ! (cd "$ROOT_DIR/backend" && DB_NOME="$TEST_DB" uv run alembic upgrade head); then
  fail CA2-EX4 "segunda execução do alembic upgrade head falhou"
fi

dump_schema_filtrado "$TEST_DB" "$TMP_DIR/after.sql" CA2-EX4
VER_AFTER="$(pg_exec "$TEST_DB" "SELECT count(*) FROM alembic_version")"

DIFF_OUT="$(diff -u "$TMP_DIR/before.sql" "$TMP_DIR/after.sql" || true)"
[[ -z "$DIFF_OUT" ]] || fail CA2-EX4 "pg_dump --schema-only mudou na segunda execução"
[[ "$VER_BEFORE" == "$VER_AFTER" ]] || fail CA2-EX4 "alembic_version mudou ($VER_BEFORE -> $VER_AFTER)"
pass CA2-EX4 "migração idempotente (diff 0 linhas)"

# CA2-ADV1: migração morta com SIGKILL durante lock e reexecutada
LOCK_ARGS="$(python3 -c '
import re, sys
txt = open(sys.argv[1], encoding="utf-8").read()
m = re.search(r"pg_advisory_xact_lock\(([^)]+)\)", txt)
if not m:
    sys.exit(1)
print(m.group(1).strip())
' "$ROOT_DIR/backend/migrations/env.py" 2>/dev/null || true)"
[[ -n "$LOCK_ARGS" ]] || fail CA2-ADV1 "pg_advisory_xact_lock(...) não encontrado em backend/migrations/env.py"

dc exec -T postgres psql -U pampa_admin -d postgres -v ON_ERROR_STOP=1 -c "DROP DATABASE IF EXISTS $KILL_DB WITH (FORCE);" >/dev/null
dc exec -T postgres psql -U pampa_admin -d postgres -v ON_ERROR_STOP=1 -c "CREATE DATABASE $KILL_DB;" >/dev/null

# Segura o advisory lock numa sessão paralela até receber SIGTERM/fechar
python3 -c '
import subprocess, sys, time
db, args = sys.argv[1], sys.argv[2]
p = subprocess.Popen(
    ["docker", "compose", "-f", sys.argv[3], "exec", "-T", "postgres",
     "psql", "-U", "pampa_admin", "-d", db],
    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
)
p.stdin.write(f"SELECT pg_advisory_lock({args});\n")
p.stdin.flush()
while True:
    time.sleep(1)
' "$KILL_DB" "$LOCK_ARGS" "$COMPOSE_FILE" &
LOCK_PID=$!

# Aguarda lock aparecer em pg_locks
WAIT_OK=0
for _ in $(seq 1 30); do
  if [[ "$(pg_exec "$KILL_DB" "SELECT count(*) FROM pg_locks WHERE locktype='advisory' AND granted")" -ge 1 ]]; then
    WAIT_OK=1
    break
  fi
  sleep 0.2
done
(( WAIT_OK == 1 )) || fail CA2-ADV1 "sessão paralela não obteve advisory lock ($LOCK_ARGS)"

(cd "$ROOT_DIR/backend" && DB_NOME="$KILL_DB" uv run alembic upgrade head >/dev/null 2>&1) &
MIG_PID=$!

# Confirma em pg_stat_activity que a migração está esperando pelo lock
WAITING=0
for _ in $(seq 1 40); do
  if [[ "$(pg_exec "$KILL_DB" "SELECT count(*) FROM pg_stat_activity WHERE datname='$KILL_DB' AND wait_event_type='Lock'")" -ge 1 ]]; then
    WAITING=1
    break
  fi
  sleep 0.2
done
(( WAITING == 1 )) || fail CA2-ADV1 "migração não ficou em espera de lock em pg_stat_activity"

kill -9 "$MIG_PID" 2>/dev/null || true
wait "$MIG_PID" 2>/dev/null || true
MIG_PID=""

kill "$LOCK_PID" 2>/dev/null || true
wait "$LOCK_PID" 2>/dev/null || true
LOCK_PID=""

# Garante limpeza de locks de sessão anterior no container
dc exec -T postgres psql -U pampa_admin -d postgres -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='$KILL_DB' AND pid <> pg_backend_pid();" >/dev/null 2>&1 || true

if ! (cd "$ROOT_DIR/backend" && DB_NOME="$KILL_DB" uv run alembic upgrade head); then
  fail CA2-ADV1 "alembic upgrade head falhou após SIGKILL"
fi

dump_schema_filtrado "$KILL_DB" "$TMP_DIR/kill_after.sql" CA2-ADV1
KILL_DIFF="$(diff -u "$TMP_DIR/before.sql" "$TMP_DIR/kill_after.sql" || true)"
[[ -z "$KILL_DIFF" ]] || fail CA2-ADV1 "schema após SIGKILL + reexecução difere da execução limpa"
pass CA2-ADV1 "SIGKILL durante lock recuperado com schema idêntico"

# CA2-ADV2: pampa_app não consegue criar tabela em dados
if dc exec -T -e PGPASSWORD="${DB_APP_SENHA:-}" postgres psql -U pampa_app -d "$TEST_DB" -v ON_ERROR_STOP=1 -c "CREATE TABLE dados.x (id int);" >/dev/null 2>&1; then
  fail CA2-ADV2 "pampa_app conseguiu executar CREATE TABLE dados.x"
fi
pass CA2-ADV2 "pampa_app impedida de criar tabela (CREATE TABLE falhou)"
