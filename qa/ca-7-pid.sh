#!/usr/bin/env bash
# CA-7 pelo PID do filho: o SIGTERM vai ao processo Python (filho do uv), não ao shell, e a ausência
# do processo é conferida por kill -0 nesse PID (pgrep -f casa o próprio shell e processos de outros).
# Uso: QA_API_PORT=8140 bash qa/ca-7-pid.sh

source "$(dirname "$0")/_lib.sh"

TMP_DIR="$(mktemp -d)"
PIDS=()
cleanup() {
  local p
  for p in "${PIDS[@]:-}"; do [[ -n "$p" ]] && kill -TERM "$p" 2>/dev/null; done
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT

require_cmd CA7PID uv
require_cmd CA7PID jq
load_env CA7PID

filho_de() { pgrep -P "$1" | head -n1; }

esperar_pronto() {
  local log="$1" i
  for i in $(seq 1 50); do
    jq -e 'select(.event == "pronto" and .rabbitmq == "conectado")' "$log" >/dev/null 2>&1 && return 0
    sleep 0.2
  done
  return 1
}

# SIGTERM no PID do filho; mede o tempo até o filho sumir e confere o código de saída do uv (pai)
derrubar_filho() {
  local nome="$1" pai="$2" filho="$3" aceita_143="${4:-0}" t0 t1 rc=0 vivo=0
  t0="$(date +%s.%N)"
  kill -TERM "$filho" || fail "CA7PID-$nome" "filho $filho não aceitou o sinal"
  wait "$pai" || rc=$?
  t1="$(date +%s.%N)"
  kill -0 "$filho" 2>/dev/null && vivo=1
  local dt
  dt="$(python3 -c "print(f'{$t1 - $t0:.3f}')")"
  # Gate 2 do Maestro: a API pode sair com 143 no SIGTERM (uvicorn refaz o sinal depois de encerrar)
  [[ "$rc" == "0" || ( "$aceita_143" == "1" && "$rc" == "143" ) ]] || fail "CA7PID-$nome" "uv/pai saiu com $rc (esperado 0; o filho $filho recebeu o SIGTERM)"
  [[ "$vivo" == "0" ]] || fail "CA7PID-$nome" "filho $filho segue vivo"
  python3 -c "import sys; sys.exit(0 if $dt <= 10 else 1)" || fail "CA7PID-$nome" "levou ${dt}s (> 10 s)"
  pass "CA7PID-$nome" "SIGTERM no PID $filho (filho de $pai): saída $rc, processo sumiu, ${dt}s"
}

for modulo in worker scheduler; do
  log="$TMP_DIR/$modulo.log"
  (cd "$ROOT_DIR/backend" && exec uv run python -m "app.$modulo" >"$log" 2>&1) &
  pai=$!
  PIDS+=("$pai")
  esperar_pronto "$log" || fail "CA7PID-$modulo" "sem a linha de pronto em 10 s"
  filho="$(filho_de "$pai")"
  [[ -n "$filho" ]] || fail "CA7PID-$modulo" "uv $pai sem processo filho"
  derrubar_filho "$modulo" "$pai" "$filho"
  jq -e 'select(.event == "encerrado")' "$log" >/dev/null || fail "CA7PID-$modulo" "sem a linha 'encerrado'"
done

# API: o dono da porta é o filho do uv
[[ -z "$(port_pid "$API_PORT")" ]] || fail CA7PID-api "porta $API_PORT ocupada"
log="$TMP_DIR/api.log"
(cd "$ROOT_DIR/backend" && exec uv run uvicorn app.main:app --port "$API_PORT" >"$log" 2>&1) &
pai=$!
PIDS+=("$pai")
wait_http_200 "http://localhost:$API_PORT/health/live" 20 || fail CA7PID-api "API não subiu"
filho="$(port_pid "$API_PORT")"
[[ -n "$filho" ]] || fail CA7PID-api "sem dono da porta $API_PORT"
derrubar_filho api "$pai" "$filho" 1
wait_port_free "$API_PORT" 5 || fail CA7PID-api "porta $API_PORT não liberou"
