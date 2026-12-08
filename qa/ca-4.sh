#!/usr/bin/env bash
# Aceitação CA-4 — Health de vida e de prontidão

source "$(dirname "$0")/_lib.sh"

TMP_DIR="$(mktemp -d)"
API_PID=""
STARTED_API=0

cleanup() {
  if [[ -f "$COMPOSE_FILE" ]]; then
    dc unpause postgres rabbitmq redis >/dev/null 2>&1 || true
    dc_env up -d --wait --wait-timeout 180 >/dev/null 2>&1 || true
  fi
  if (( STARTED_API == 1 )) && [[ -n "$API_PID" ]]; then
    kill -TERM "$API_PID" 2>/dev/null || true
    wait "$API_PID" 2>/dev/null || true
  fi
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT

require_cmd CA4-EX1 docker
require_cmd CA4-EX1 curl
require_cmd CA4-EX1 jq
require_cmd CA4-EX1 uv
require_cmd CA4-EX1 ss
require_file CA4-EX1 "$COMPOSE_FILE"
require_dir CA4-EX1 "$ROOT_DIR/backend"
load_env CA4-EX1

dc_env up -d --wait --wait-timeout 180 >/dev/null || fail CA4-EX1 "infra não subiu"

if [[ -z "$(port_pid 8040)" ]]; then
  (cd "$ROOT_DIR/backend" && uv run uvicorn app.main:app --port 8040 >"$TMP_DIR/api.log" 2>&1) &
  API_PID=$!
  STARTED_API=1
  wait_http_200 "http://localhost:8040/health/live" 20 || fail CA4-EX1 "API não subiu na porta 8040"
fi

check_ready_shape() {
  local exemplo="$1"
  local body_file="$2"
  local expected_status="$3"
  local pg_st="$4" rmq_st="$5" red_st="$6"
  jq -e --arg st "$expected_status" --arg pg "$pg_st" --arg rmq "$rmq_st" --arg red "$red_st" '
    (keys | sort) == ["dependencias", "status"]
    and .status == $st
    and (.dependencias | keys | sort) == ["postgres", "rabbitmq", "redis"]
    and .dependencias.postgres == $pg
    and .dependencias.rabbitmq == $rmq
    and .dependencias.redis == $red
  ' "$body_file" >/dev/null 2>&1 || fail "$exemplo" "corpo inválido em /health/ready: $(cat "$body_file")"
}

# CA4-EX1: tudo no ar -> live 200, ready 200 com as 3 ok
LIVE_CODE="$(curl -s -o "$TMP_DIR/live.json" -w '%{http_code}' --max-time 2 http://localhost:8040/health/live || true)"
[[ "$LIVE_CODE" == "200" ]] || fail CA4-EX1 "/health/live retornou HTTP $LIVE_CODE"
jq -e '.status == "ok"' "$TMP_DIR/live.json" >/dev/null 2>&1 || fail CA4-EX1 "corpo inválido em /health/live"

READY_CODE="$(curl -s -o "$TMP_DIR/ready.json" -w '%{http_code}' --max-time 5 http://localhost:8040/health/ready || true)"
[[ "$READY_CODE" == "200" ]] || fail CA4-EX1 "/health/ready retornou HTTP $READY_CODE"
check_ready_shape CA4-EX1 "$TMP_DIR/ready.json" "ok" "ok" "ok" "ok"
pass CA4-EX1 "/health/live e /health/ready 200 com todas dependências ok"

PID_BEFORE="$(port_pid 8040)"
[[ -n "$PID_BEFORE" ]] || fail CA4-EX2 "PID dono da porta 8040 não encontrado"

# CA4-EX2: parar e religar cada uma das 3 dependências sem reiniciar a API
for dep in redis postgres rabbitmq; do
  dc stop "$dep" >/dev/null || fail CA4-EX2 "falha ao parar $dep"
  READY_CODE="$(curl -s -o "$TMP_DIR/ready_${dep}.json" -w '%{http_code}' --max-time 6 http://localhost:8040/health/ready || true)"
  [[ "$READY_CODE" == "503" ]] || fail CA4-EX2 "com $dep parado, /health/ready retornou HTTP $READY_CODE (esperado 503)"
  pg_e="ok"; rmq_e="ok"; red_e="ok"
  case "$dep" in
    postgres) pg_e="falha" ;;
    rabbitmq) rmq_e="falha" ;;
    redis) red_e="falha" ;;
  esac
  check_ready_shape CA4-EX2 "$TMP_DIR/ready_${dep}.json" "indisponivel" "$pg_e" "$rmq_e" "$red_e"

  LIVE_CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 2 http://localhost:8040/health/live || true)"
  [[ "$LIVE_CODE" == "200" ]] || fail CA4-EX2 "com $dep parado, /health/live retornou HTTP $LIVE_CODE"

  dc_env up -d --wait --wait-timeout 180 "$dep" >/dev/null || fail CA4-EX2 "falha ao religar $dep"
  wait_http_200 "http://localhost:8040/health/ready" 30 || fail CA4-EX2 "/health/ready não voltou a 200 em 30s após religar $dep"
  PID_AFTER="$(port_pid 8040)"
  [[ "$PID_BEFORE" == "$PID_AFTER" ]] || fail CA4-EX2 "PID da API mudou após ciclo de $dep ($PID_BEFORE -> $PID_AFTER)"
done
pass CA4-EX2 "stop/start de redis, postgres e rabbitmq retorna 503 e volta a 200 sem reiniciar API"

# CA4-ADV1: postgres pausado -> 503 em <= 5.0s e /health/live 200 em < 1s
dc pause postgres >/dev/null || fail CA4-ADV1 "falha ao pausar postgres"
CURL_RES="$(curl -s --max-time 5 -o "$TMP_DIR/ready_pause.json" -w '%{http_code} %{time_total}' http://localhost:8040/health/ready)" || {
  fail CA4-ADV1 "curl em /health/ready com postgres pausado saiu diferente de 0 (estourou 5s)"
}
PAUSE_CODE="${CURL_RES%% *}"
PAUSE_TIME="${CURL_RES#* }"
[[ "$PAUSE_CODE" == "503" ]] || fail CA4-ADV1 "com postgres pausado, /health/ready retornou HTTP $PAUSE_CODE (esperado 503)"
python3 -c "import sys; sys.exit(0 if float('${PAUSE_TIME/,/.}') <= 5.0 else 1)" || fail CA4-ADV1 "/health/ready levou ${PAUSE_TIME}s (> 5.0s)"
check_ready_shape CA4-ADV1 "$TMP_DIR/ready_pause.json" "indisponivel" "falha" "ok" "ok"

LIVE_PAUSE="$(curl -s --max-time 1 -o /dev/null -w '%{http_code}' http://localhost:8040/health/live)" || {
  fail CA4-ADV1 "/health/live com postgres pausado estourou 1s"
}
[[ "$LIVE_PAUSE" == "200" ]] || fail CA4-ADV1 "/health/live retornou $LIVE_PAUSE"

dc unpause postgres >/dev/null || fail CA4-ADV1 "falha no unpause de postgres"
wait_http_200 "http://localhost:8040/health/ready" 30 || fail CA4-ADV1 "/health/ready não voltou a 200 após unpause"
pass CA4-ADV1 "postgres pausado responde 503 em ${PAUSE_TIME}s e volta a 200 após unpause"

# CA4-ADV2: redis e rabbitmq parados simultaneamente -> 503 nomeando ambos
dc stop redis rabbitmq >/dev/null || fail CA4-ADV2 "falha ao parar redis e rabbitmq"
READY_BOTH="$(curl -s -o "$TMP_DIR/ready_both.json" -w '%{http_code}' --max-time 6 http://localhost:8040/health/ready || true)"
[[ "$READY_BOTH" == "503" ]] || fail CA4-ADV2 "com redis+rabbitmq parados retornou HTTP $READY_BOTH"
check_ready_shape CA4-ADV2 "$TMP_DIR/ready_both.json" "indisponivel" "ok" "falha" "falha"
dc_env up -d --wait --wait-timeout 180 redis rabbitmq >/dev/null || fail CA4-ADV2 "falha ao religar redis e rabbitmq"
wait_http_200 "http://localhost:8040/health/ready" 30 || fail CA4-ADV2 "/health/ready não voltou a 200 após religar redis e rabbitmq"
pass CA4-ADV2 "redis e rabbitmq parados simultaneamente nomeados como falha"
