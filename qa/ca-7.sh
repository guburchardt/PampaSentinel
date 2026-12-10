#!/usr/bin/env bash
# Aceitação CA-7 — Três processos (API, worker, scheduler) sobem e descem limpos

source "$(dirname "$0")/_lib.sh"

TMP_DIR="$(mktemp -d)"
PIDS_TO_KILL=()

cleanup() {
  for p in "${PIDS_TO_KILL[@]:-}"; do
    if [[ -n "$p" ]] && kill -0 "$p" 2>/dev/null; then
      kill -TERM "$p" 2>/dev/null || true
      wait "$p" 2>/dev/null || true
    fi
  done
  dep_restore_all
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT

require_cmd CA7-EX1 docker
require_cmd CA7-EX1 curl
require_cmd CA7-EX1 jq
require_cmd CA7-EX1 uv
require_cmd CA7-EX1 ss
require_cmd CA7-EX1 date
require_file CA7-EX1 "$COMPOSE_FILE"
require_dir CA7-EX1 "$ROOT_DIR/backend"
load_env CA7-EX1

dep_up rabbitmq || fail CA7-EX1 "rabbitmq não subiu"

# Garante venv sincronizado antes para uv run não escrever texto no stderr
(cd "$ROOT_DIR/backend" && uv sync --quiet) || fail CA7-EX1 "uv sync falhou no backend"

wait_log_pronto() {
  local exemplo="$1"
  local logfile="$2"
  local max_s="${3:-10}"
  local i=0
  while (( i < max_s * 5 )); do
    if [[ -f "$logfile" ]] && jq -e 'select(.event == "pronto" and .rabbitmq == "conectado")' "$logfile" >/dev/null 2>&1; then
      return 0
    fi
    sleep 0.2
    ((i++))
  done
  fail "$exemplo" "log não atingiu pronto+rabbitmq=conectado em ${max_s}s: $(cat "$logfile" 2>/dev/null || true)"
}

sigterm_and_check_exit() {
  local exemplo="$1"
  local pid="$2"
  local logfile="$3"
  local allow_143="${4:-0}"
  local t0 t1 elapsed rc=0
  t0="$(date +%s.%N)"
  kill -TERM "$pid" 2>/dev/null || fail "$exemplo" "processo $pid já havia morrido antes do SIGTERM"
  wait "$pid" || rc=$?
  t1="$(date +%s.%N)"
  elapsed="$(python3 -c "print(f'{float(\"$t1\") - float(\"$t0\"):.3f}')")"
  python3 -c "import sys; sys.exit(0 if float('$elapsed') <= 10.0 else 1)" \
    || fail "$exemplo" "SIGTERM demorou ${elapsed}s (> 10s)"

  if (( allow_143 == 1 )); then
    [[ "$rc" == "0" || "$rc" == "143" ]] || fail "$exemplo" "exit code=$rc (esperado 0 ou 143)"
  else
    [[ "$rc" == "0" ]] || fail "$exemplo" "exit code=$rc (esperado 0)"
  fi

  assert_all_json_lines "$exemplo" "$logfile"
  jq -e 'select(.event == "encerrado")' "$logfile" >/dev/null 2>&1 \
    || fail "$exemplo" "evento 'encerrado' ausente no log após SIGTERM"
}

# Certifica que não há worker/scheduler/API antigos interferindo na contagem
if pgrep -f '[a]pp\.worker' >/dev/null 2>&1 || pgrep -f '[a]pp\.scheduler' >/dev/null 2>&1; then
  fail CA7-EX1 "já existe app.worker ou app.scheduler rodando no ambiente"
fi
if [[ -n "$(port_pid "$API_PORT")" ]]; then
  fail CA7-EX4 "porta $API_PORT já está ocupada antes do teste do CA-7"
fi

# CA7-EX1: worker sobe, loga JSON, SIGTERM sai 0 em <= 10s
LOG_W="$TMP_DIR/worker.log"
(cd "$ROOT_DIR/backend" && exec uv run python -m app.worker >"$LOG_W" 2>&1) &
W_PID=$!
PIDS_TO_KILL+=("$W_PID")
wait_log_pronto CA7-EX1 "$LOG_W" 10
sigterm_and_check_exit CA7-EX1 "$W_PID" "$LOG_W" 0
pass CA7-EX1 "worker conectou no RabbitMQ, logou JSON e encerrou com 0 no SIGTERM"

# CA7-EX2: scheduler sobe, loga JSON, SIGTERM sai 0 em <= 10s
LOG_S="$TMP_DIR/scheduler.log"
(cd "$ROOT_DIR/backend" && exec uv run python -m app.scheduler >"$LOG_S" 2>&1) &
S_PID=$!
PIDS_TO_KILL+=("$S_PID")
wait_log_pronto CA7-EX2 "$LOG_S" 10
sigterm_and_check_exit CA7-EX2 "$S_PID" "$LOG_S" 0
pass CA7-EX2 "scheduler conectou no RabbitMQ, logou JSON e encerrou com 0 no SIGTERM"

# CA7-EX3: worker + scheduler juntos -> 2 conexões no RabbitMQ -> 0 após SIGTERM
LOG_W2="$TMP_DIR/worker2.log"
LOG_S2="$TMP_DIR/scheduler2.log"
(cd "$ROOT_DIR/backend" && exec uv run python -m app.worker >"$LOG_W2" 2>&1) &
W2_PID=$!
PIDS_TO_KILL+=("$W2_PID")
(cd "$ROOT_DIR/backend" && exec uv run python -m app.scheduler >"$LOG_S2" 2>&1) &
S2_PID=$!
PIDS_TO_KILL+=("$S2_PID")

wait_log_pronto CA7-EX3 "$LOG_W2" 10
wait_log_pronto CA7-EX3 "$LOG_S2" 10

rmq_conn_count() {
  python3 -c '
import base64, json, os, urllib.request
user = os.environ.get("RABBITMQ_USUARIO", "")
pwd = os.environ.get("RABBITMQ_SENHA", "")
auth = base64.b64encode(f"{user}:{pwd}".encode()).decode()
req = urllib.request.Request(
    "http://localhost:15682/api/connections",
    headers={"Authorization": f"Basic {auth}"},
)
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
with opener.open(req, timeout=5) as resp:
    print(len(json.loads(resp.read().decode())))
' 2>/dev/null || echo -1
}

rmq_conn_nomes() {
  python3 - <<'PY' 2>/dev/null || echo "?"
import base64, json, os, urllib.request
auth = base64.b64encode((os.environ["RABBITMQ_USUARIO"] + ":" + os.environ["RABBITMQ_SENHA"]).encode()).decode()
req = urllib.request.Request("http://localhost:15682/api/connections", headers={"Authorization": "Basic " + auth})
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
with opener.open(req, timeout=5) as resp:
    print(", ".join(sorted((c.get("user_provided_name") or c.get("name", "?")) for c in json.loads(resp.read().decode()))))
PY
}

# Roteiro do ajuste (5): só worker e scheduler conectados, com a API parada. Registro: quem escuta na porta de teste da
# API e a lista de conexões que o RabbitMQ enxerga.
[[ -z "$(port_pid "$API_PORT")" ]] || fail CA7-EX3 "a API de teste (porta $API_PORT) está no ar durante a contagem"
printf '[INFO] API de teste parada: nada escutando na porta %s\n' "$API_PORT"
CONNS=""
for _ in $(seq 1 25); do
  CONNS="$(rmq_conn_count)"
  [[ "$CONNS" == "2" ]] && break
  sleep 0.2
done
[[ "$CONNS" == "2" ]] || fail CA7-EX3 "conexões no RabbitMQ='$CONNS' (esperado 2)"
printf '[INFO] conexões no RabbitMQ com worker e scheduler no ar: %s (%s)\n' "$CONNS" "$(rmq_conn_nomes)"

sigterm_and_check_exit CA7-EX3 "$W2_PID" "$LOG_W2" 0
sigterm_and_check_exit CA7-EX3 "$S2_PID" "$LOG_S2" 0

CONNS_AFTER=""
for _ in $(seq 1 50); do
  CONNS_AFTER="$(rmq_conn_count)"
  [[ "$CONNS_AFTER" == "0" ]] && break
  sleep 0.2
done
[[ "$CONNS_AFTER" == "0" ]] || fail CA7-EX3 "conexões no RabbitMQ após SIGTERM='$CONNS_AFTER' (esperado 0)"
printf '[INFO] conexões no RabbitMQ depois dos dois SIGTERM: %s\n' "$CONNS_AFTER"
pass CA7-EX3 "contagem de conexões no RabbitMQ: 2 no ar -> 0 após SIGTERM"

# CA7-EX4: API com --reload (AGENTS.md) responde /health/live 200; API sem --reload encerra no SIGTERM
LOG_API_REL="$TMP_DIR/api_reload.log"
(cd "$ROOT_DIR/backend" && exec uv run uvicorn app.main:app --reload --port "$API_PORT" >"$LOG_API_REL" 2>&1) &
API_REL_PID=$!
PIDS_TO_KILL+=("$API_REL_PID")
wait_http_200 "http://localhost:$API_PORT/health/live" 20 || fail CA7-EX4 "API com --reload não respondeu /health/live 200"
kill -TERM "$API_REL_PID" 2>/dev/null || true
wait "$API_REL_PID" 2>/dev/null || true
wait_port_free "$API_PORT" 10 || fail CA7-EX4 "porta $API_PORT não liberou após parar API com --reload"

LOG_API="$TMP_DIR/api.log"
(cd "$ROOT_DIR/backend" && exec uv run uvicorn app.main:app --port "$API_PORT" >"$LOG_API" 2>&1) &
API_PID=$!
PIDS_TO_KILL+=("$API_PID")
wait_http_200 "http://localhost:$API_PORT/health/live" 20 || fail CA7-EX4 "API sem --reload não respondeu /health/live 200"
sigterm_and_check_exit CA7-EX4 "$API_PID" "$LOG_API" 1
wait_port_free "$API_PORT" 10 || fail CA7-EX4 "porta $API_PORT não liberou em 10s após SIGTERM da API"
pass CA7-EX4 "API sobe com comando AGENTS.md e encerra limpa no SIGTERM"

# CA7-ADV1: SIGTERM 0,5s após start do worker -> sai 0 em <= 10s e sem processo órfão
LOG_FAST="$TMP_DIR/worker_fast.log"
(cd "$ROOT_DIR/backend" && exec uv run python -m app.worker >"$LOG_FAST" 2>&1) &
WF_PID=$!
PIDS_TO_KILL+=("$WF_PID")
sleep 0.5
t0="$(date +%s.%N)"
kill -TERM "$WF_PID" 2>/dev/null || true
rc=0
wait "$WF_PID" || rc=$?
t1="$(date +%s.%N)"
elapsed="$(python3 -c "print(f'{float(\"$t1\") - float(\"$t0\"):.3f}')")"
[[ "$rc" == "0" ]] || fail CA7-ADV1 "worker após SIGTERM rápido saiu com $rc (esperado 0)"
python3 -c "import sys; sys.exit(0 if float('$elapsed') <= 10.0 else 1)" || fail CA7-ADV1 "demorou ${elapsed}s (> 10s)"
if pgrep -f '[a]pp\.worker' >/dev/null 2>&1; then
  fail CA7-ADV1 "processo app.worker permaneceu vivo após SIGTERM"
fi
pass CA7-ADV1 "SIGTERM 0,5s após start encerra limpo com 0"

# CA7-ADV2: RabbitMQ parado -> worker faz retry com log JSON -> SIGTERM durante retry sai 0
dep_down rabbitmq || fail CA7-ADV2 "falha ao parar rabbitmq"
if [[ "$QA_PROXY" == "1" ]]; then
  printf '[INFO] modo proxy (QA_PROXY=1): quem caiu foi o proxy do QA, não o RabbitMQ\n'
else
  RMQ_ESTADO="$(docker inspect -f '{{.State.Status}}' "$(dc ps -aq rabbitmq)" 2>/dev/null)"
  RMQ_TCP=aberta
  (exec 3<>"/dev/tcp/127.0.0.1/${RABBITMQ_PORTA:-5682}") 2>/dev/null || RMQ_TCP=recusada
  printf '[INFO] RabbitMQ parado de verdade: container=%s, conexão TCP à porta %s=%s\n' "$RMQ_ESTADO" "${RABBITMQ_PORTA:-5682}" "$RMQ_TCP"
  [[ "$RMQ_ESTADO" == "exited" && "$RMQ_TCP" == "recusada" ]] || fail CA7-ADV2 "RabbitMQ não parou de verdade (container=$RMQ_ESTADO, tcp=$RMQ_TCP)"
fi
LOG_RETRY="$TMP_DIR/worker_retry.log"
(cd "$ROOT_DIR/backend" && exec uv run python -m app.worker >"$LOG_RETRY" 2>&1) &
WR_PID=$!
PIDS_TO_KILL+=("$WR_PID")

RETRY_OK=0
for _ in $(seq 1 75); do
  if [[ -f "$LOG_RETRY" ]] && jq -e 'select(.event == "rabbitmq_indisponivel")' "$LOG_RETRY" >/dev/null 2>&1; then
    RETRY_OK=1
    break
  fi
  sleep 0.2
done
(( RETRY_OK == 1 )) || fail CA7-ADV2 "worker não logou evento JSON rabbitmq_indisponivel com RabbitMQ parado"
printf '[INFO] primeira linha JSON de retry: %s\n' "$(jq -c 'select(.event == "rabbitmq_indisponivel") | {event, level, nova_tentativa_em_s, excecao, timestamp}' "$LOG_RETRY" | head -n 1)"

t0="$(date +%s.%N)"
kill -TERM "$WR_PID" 2>/dev/null || fail CA7-ADV2 "worker morreu antes do SIGTERM durante retry"
rc=0
wait "$WR_PID" || rc=$?
t1="$(date +%s.%N)"
elapsed="$(python3 -c "print(f'{float(\"$t1\") - float(\"$t0\"):.3f}')")"
[[ "$rc" == "0" ]] || fail CA7-ADV2 "worker durante retry saiu com $rc no SIGTERM (esperado 0)"
python3 -c "import sys; sys.exit(0 if float('$elapsed') <= 10.0 else 1)" || fail CA7-ADV2 "SIGTERM durante retry demorou ${elapsed}s (> 10s)"
assert_all_json_lines CA7-ADV2 "$LOG_RETRY"
if pgrep -f '[a]pp\.worker' >/dev/null 2>&1; then
  fail CA7-ADV2 "app.worker permaneceu vivo após SIGTERM no retry"
fi
printf '[INFO] SIGTERM durante o retry: saída=%s em %ss; pgrep -f [a]pp.worker vazio\n' "$rc" "$elapsed"
dep_up rabbitmq || fail CA7-ADV2 "falha ao religar rabbitmq"
pass CA7-ADV2 "retry com RabbitMQ parado só emite JSON e encerra com 0 no SIGTERM"

# CA7-ADV3: senha do RabbitMQ e URL amqp://usuario:senha@ ausentes nos logs
for f in "$LOG_W" "$LOG_S" "$LOG_W2" "$LOG_S2" "$LOG_API" "$LOG_FAST" "$LOG_RETRY"; do
  if [[ -n "${RABBITMQ_SENHA:-}" ]] && grep -qF -- "$RABBITMQ_SENHA" "$f"; then
    fail CA7-ADV3 "senha do RabbitMQ vazou no log $f"
  fi
  if grep -qE 'amqp://[^:]+:[^*@][^@]*@' "$f"; then
    fail CA7-ADV3 "URL amqp://usuario:senha@ vazou no log $f"
  fi
done
pass CA7-ADV3 "nenhum segredo ou URL com senha nos logs dos três processos"
