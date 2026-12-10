#!/usr/bin/env bash
# Aceitação CA-5, ajuste (3a): cada item do ajuste vira 401 na rota GET /api/me, com um emissor local (JWKS próprio, sem
# Keycloak) que isola o campo: o token de controle, com tudo certo, dá 200; cada variação muda um campo só e dá 401, e o
# log da API diz o motivo (iss, aud, expirado, alg). Não toca em container nenhum.

source "$(dirname "$0")/_lib.sh"
export NO_PROXY=localhost,127.0.0.1

TMP_DIR="$(mktemp -d)"
EMISSOR_PID=""
API_PID=""
cleanup() {
  for p in "$API_PID" "$EMISSOR_PID"; do
    if [[ -n "$p" ]]; then
      kill -TERM "$p" 2>/dev/null || true
      wait "$p" 2>/dev/null || true
    fi
  done
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT

require_cmd CA5-LOCAL curl
require_cmd CA5-LOCAL jq
require_cmd CA5-LOCAL uv
load_env CA5-LOCAL
ISSUER="${OIDC_ISSUER:-http://localhost:8190/realms/pampasentinel}"
AUD="${OIDC_AUDIENCE:-pampasentinel-api}"
[[ -z "$(port_pid "$API_PORT")" ]] || fail CA5-LOCAL "porta $API_PORT ocupada; use QA_API_PORT"

(cd "$ROOT_DIR/backend" && exec uv run python "$ROOT_DIR/qa/ca-5-emissor-local.py" "$TMP_DIR/emissor.json" "$ISSUER" "$AUD") &
EMISSOR_PID=$!
for _ in $(seq 1 100); do [[ -s "$TMP_DIR/emissor.json" ]] && break; sleep 0.1; done
[[ -s "$TMP_DIR/emissor.json" ]] || fail CA5-LOCAL "emissor local não gravou o JWKS"
JWKS_LOCAL="$(jq -r .jwks_url "$TMP_DIR/emissor.json")"
printf '[INFO] emissor local: %s (issuer esperado pela API: %s, aud: %s)\n' "$JWKS_LOCAL" "$ISSUER" "$AUD"

# A API lê o JWKS do emissor local; o Keycloak do compose não participa.
(cd "$ROOT_DIR/backend" && OIDC_JWKS_URL="$JWKS_LOCAL" exec uv run uvicorn app.main:app --port "$API_PORT" >"$TMP_DIR/api.log" 2>&1) &
API_PID=$!
wait_http_200 "http://localhost:$API_PORT/health/live" 20 || fail CA5-LOCAL "API não subiu na porta $API_PORT"

token() { jq -r --arg c "$1" '.tokens[$c]' "$TMP_DIR/emissor.json"; }
chamar() { curl -s -o "$TMP_DIR/$1.json" -w '%{http_code}' --max-time 5 -H "Authorization: Bearer $(token "$1")" "http://localhost:$API_PORT/api/me"; }
motivo_da_ultima_recusa() { jq -r 'select(.event == "token_recusado") | .motivo' "$TMP_DIR/api.log" | tail -n 1; }

CODE="$(chamar controle)"
[[ "$CODE" == "200" ]] || fail CA5-LOCAL "controle (tudo certo, assinado pelo emissor local) retornou $CODE: $(cat "$TMP_DIR/controle.json")"
jq -e '.usuario == "qa.emissor.local"' "$TMP_DIR/controle.json" >/dev/null || fail CA5-LOCAL "controle sem o usuário esperado"
pass CA5-LOCAL-CONTROLE "token válido do emissor local: 200 em /api/me (o emissor local é aceito; só o campo mudado reprova)"

verificar() {
  local caso="$1" motivo="$2" antes depois codigo
  antes="$(grep -c '"token_recusado"' "$TMP_DIR/api.log" || true)"
  codigo="$(chamar "$caso")"
  [[ "$codigo" == "401" ]] || fail "CA5-LOCAL-$caso" "esperado 401, obtido $codigo ($(cat "$TMP_DIR/$caso.json"))"
  jq -e '.codigo == "token_invalido" and (.trace_id | test("^[0-9a-f]{32}$"))' "$TMP_DIR/$caso.json" >/dev/null \
    || fail "CA5-LOCAL-$caso" "envelope inesperado: $(cat "$TMP_DIR/$caso.json")"
  sleep 0.3
  depois="$(grep -c '"token_recusado"' "$TMP_DIR/api.log" || true)"
  (( depois == antes + 1 )) || fail "CA5-LOCAL-$caso" "esperada 1 linha token_recusado nova, vieram $((depois - antes))"
  [[ "$(motivo_da_ultima_recusa)" == "$motivo" ]] \
    || fail "CA5-LOCAL-$caso" "motivo no log '$(motivo_da_ultima_recusa)', esperado '$motivo'"
  pass "CA5-LOCAL-$caso" "401 token_invalido, motivo no log = $motivo"
}

verificar exp_menos_60s expirado
verificar iss_outro_realm iss
verificar aud_errada aud
verificar alg_none alg
verificar hs256_chave_publica alg

# O controle continua 200 depois das recusas (a API e o JWKS não ficaram em estado ruim)
[[ "$(chamar controle)" == "200" ]] || fail CA5-LOCAL "controle deixou de dar 200 depois das recusas"
pass CA5-LOCAL "controle volta a 200 depois das cinco recusas"
