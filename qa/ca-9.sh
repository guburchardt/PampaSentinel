#!/usr/bin/env bash
# Aceitação CA-9 — Observabilidade com trace_id (logs JSON, Prometheus, Loki, Tempo)

source "$(dirname "$0")/_lib.sh"

TMP_DIR="$(mktemp -d)"
API_PID=""

cleanup() {
  if [[ -n "$API_PID" ]] && kill -0 "$API_PID" 2>/dev/null; then
    kill -TERM "$API_PID" 2>/dev/null || true
    wait "$API_PID" 2>/dev/null || true
  fi
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT

require_cmd CA9-EX1 docker
require_cmd CA9-EX1 curl
require_cmd CA9-EX1 jq
require_cmd CA9-EX1 uv
require_cmd CA9-EX1 python3
require_file CA9-EX1 "$COMPOSE_FILE"
require_file CA9-EX1 "$ROOT_DIR/scripts/token-dev.py"
require_dir CA9-EX1 "$ROOT_DIR/backend"
load_env CA9-EX1

if [[ -z "${GRAFANA_ADMIN_SENHA:-}" ]]; then
  fail CA9-EX2 "GRAFANA_ADMIN_SENHA vazia no .env (necessária para --profile obs)"
fi

if ! dc_env --profile obs up -d --wait --wait-timeout 180; then
  fail CA9-EX2 "compose --profile obs up -d --wait falhou"
fi

# Confere portas do profile obs em 127.0.0.1 (D22 / Ajuste CA-9 14)
check_obs_port() {
  local svc="$1" internal="$2" expected="$3"
  local mapped
  mapped="$(dc --profile obs port "$svc" "$internal" 2>/dev/null || true)"
  [[ "$mapped" == "127.0.0.1:${expected}" ]] || fail CA9-EX2 "$svc:$internal publicado em '$mapped', esperado 127.0.0.1:${expected}"
}
check_obs_port otel-collector 4318 4348
check_obs_port prometheus 9090 9140
check_obs_port loki 3100 3140
check_obs_port tempo 3200 3240
check_obs_port grafana 3000 3040

if [[ -n "$(port_pid 8040)" ]]; then
  fail CA9-EX1 "porta 8040 já está ocupada; pare a API antes de rodar CA-9 para capturar o stdout completo"
fi

(cd "$ROOT_DIR/backend" && uv sync --quiet) || fail CA9-EX1 "uv sync falhou"

LOG_API="$TMP_DIR/api.log"
# Gate 2: medição do CA-9 roda sem --reload
(cd "$ROOT_DIR/backend" && OTEL_EXPORTER_OTLP_ENDPOINT="http://localhost:4348" uv run uvicorn app.main:app --port 8040 >"$LOG_API" 2>&1) &
API_PID=$!
wait_http_200 "http://localhost:8040/health/live" 20 || fail CA9-EX1 "API não subiu na porta 8040"

TOKEN_DEV="$(python3 "$ROOT_DIR/scripts/token-dev.py")" || fail CA9-EX1 "token-dev.py falhou"
TOKEN_BAD="$(python3 -c 'import sys; t=sys.argv[1]; print(t[:-1]+("A" if t[-1]!="A" else "B"))' "$TOKEN_DEV")"

# Requisições positivas e adversariais
C200="$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $TOKEN_DEV" http://localhost:8040/api/me)"
[[ "$C200" == "200" ]] || fail CA9-EX1 "GET /api/me com token válido retornou $C200"

CLIVE="$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8040/health/live)"
[[ "$CLIVE" == "200" ]] || fail CA9-EX1 "GET /health/live retornou $CLIVE"

C401_1="$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $TOKEN_BAD" http://localhost:8040/api/me)"
[[ "$C401_1" == "401" ]] || fail CA9-ADV1 "token adulterado retornou $C401_1"

C401_2="$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer token.invalido.expirado" http://localhost:8040/api/me)"
[[ "$C401_2" == "401" ]] || fail CA9-ADV1 "token malformado retornou $C401_2"

RAW_ID="rota-crua-ca9-99999"
C404="$(curl -s -o /dev/null -w '%{http_code}' "http://localhost:8040/api/me/${RAW_ID}")"
[[ "$C404" == "404" ]] || fail CA9-ADV2 "GET /api/me/${RAW_ID} retornou $C404"

# Pequena espera para flush de logs locais
sleep 1

# CA9-EX1 & CA9-ADV1: valida todas as linhas JSON, trace_id e ausência de segredos/PII
assert_all_json_lines CA9-EX1 "$LOG_API"
if ! jq -se 'all(.[]; has("trace_id"))' "$LOG_API" >/dev/null 2>&1; then
  fail CA9-EX1 "há linha no log sem campo trace_id"
fi
HTTP_REQ_COUNT="$(jq -s '[.[] | select(.event == "http_requisicao")] | length' "$LOG_API")"
(( HTTP_REQ_COUNT >= 5 )) || fail CA9-EX1 "esperadas >=5 linhas event=http_requisicao, encontradas $HTTP_REQ_COUNT"

if ! jq -se 'all(.[] | select(.event == "http_requisicao"); (.trace_id | type == "string" and test("^[0-9a-f]{32}$")))' "$LOG_API" >/dev/null 2>&1; then
  fail CA9-EX1 "linha http_requisicao com trace_id inválido (esperado 32 hex)"
fi

if grep -qF -- "$TOKEN_DEV" "$LOG_API" || grep -qF -- "$TOKEN_BAD" "$LOG_API"; then
  fail CA9-EX1 "token vazou em api.log"
fi
if grep -iq 'authorization' "$LOG_API"; then
  fail CA9-EX1 "palavra 'authorization' encontrada em api.log"
fi
if grep -qE 'Bearer [A-Za-z0-9._-]+' "$LOG_API"; then
  fail CA9-EX1 "header Bearer <token> encontrado em api.log"
fi
if [[ -n "${KEYCLOAK_DEV_USUARIO:-}" ]] && grep -qF -- "$KEYCLOAK_DEV_USUARIO" "$LOG_API"; then
  fail CA9-ADV1 "nome de usuário do .env (${KEYCLOAK_DEV_USUARIO}) vazou em api.log"
fi
pass CA9-EX1 "logs JSON com trace_id 32-hex e zero vazamento de token/authorization/usuário"

# CA9-EX2: em até 60s, métrica no Prometheus, linha no Loki e trace_id no Tempo
PROM_OK=0
LOKI_TRACE_ID=""
TEMPO_OK=0

NS_END="$(($(date +%s) + 60))000000000"
NS_START="$(($(date +%s) - 300))000000000"

for _ in $(seq 1 30); do
  if (( PROM_OK == 0 )); then
    PROM_JSON="$(curl -sf --get --data-urlencode 'query={__name__=~"http.*"}' "http://localhost:9140/api/v1/query" || true)"
    if [[ -n "$PROM_JSON" ]] && printf '%s' "$PROM_JSON" | jq -e '
      .status == "success"
      and ([.data.result[] | select(
        ([.metric | to_entries[] | select(.value == "/api/me")] | length) > 0
        and ((.value[1] | tonumber) >= 1)
      )] | length) >= 1
    ' >/dev/null 2>&1; then
      PROM_OK=1
    fi
  fi

  if [[ -z "$LOKI_TRACE_ID" ]]; then
    LOKI_JSON="$(curl -sf --get \
      --data-urlencode 'query={service_name="pampasentinel-api"} |= "/api/me"' \
      --data-urlencode "start=$NS_START" \
      --data-urlencode "end=$NS_END" \
      "http://localhost:3140/loki/api/v1/query_range" || true)"
    if [[ -n "$LOKI_JSON" ]]; then
      LOKI_TRACE_ID="$(printf '%s' "$LOKI_JSON" | jq -r '
        [.data.result[].values[][1] | (try fromjson catch empty) | select(.rota == "/api/me") | .trace_id] | first // empty
      ' || true)"
    fi
  fi

  if [[ -n "$LOKI_TRACE_ID" ]] && (( TEMPO_OK == 0 )); then
    TEMPO_JSON="$(curl -sf "http://localhost:3240/api/traces/${LOKI_TRACE_ID}" || true)"
    if [[ -n "$TEMPO_JSON" ]] && printf '%s' "$TEMPO_JSON" | jq -e '
      ([.batches[]?.scopeSpans[]?.spans[]?] | length) >= 1
      or ([.resourceSpans[]?.scopeSpans[]?.spans[]?] | length) >= 1
    ' >/dev/null 2>&1; then
      TEMPO_OK=1
    fi
  fi

  if (( PROM_OK == 1 && TEMPO_OK == 1 )) && [[ -n "$LOKI_TRACE_ID" ]]; then
    break
  fi
  sleep 2
done

(( PROM_OK == 1 )) || fail CA9-EX2 "Prometheus não retornou série HTTP com rota /api/me >= 1 em 60s"
[[ -n "$LOKI_TRACE_ID" ]] || fail CA9-EX2 "Loki não retornou linha de /api/me com trace_id em 60s"
(( TEMPO_OK == 1 )) || fail CA9-EX2 "Tempo não retornou spans para trace_id=$LOKI_TRACE_ID em 60s"

# CA9-ADV2: 404 com caminho cru não pode aparecer em label no Prometheus
PROM_404_JSON="$(curl -sf --get --data-urlencode 'query={__name__=~"http.*"}' "http://localhost:9140/api/v1/query" || true)"
if printf '%s' "$PROM_404_JSON" | grep -qF "$RAW_ID"; then
  fail CA9-ADV2 "caminho cru '$RAW_ID' de 404 vazou em série do Prometheus"
fi
pass CA9-EX2 "Prometheus, Loki e Tempo correlacionados via trace_id=$LOKI_TRACE_ID sem vazamento de rota 404"
