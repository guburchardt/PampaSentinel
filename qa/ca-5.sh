#!/usr/bin/env bash
# Aceitação CA-5 — Rota protegida valida o JWT (GET /api/me) e CORS

source "$(dirname "$0")/_lib.sh"

TMP_DIR="$(mktemp -d)"
API_PID=""
STARTED_API=0

cleanup() {
  dep_restore_all
  if (( STARTED_API == 1 )) && [[ -n "$API_PID" ]]; then
    kill -TERM "$API_PID" 2>/dev/null || true
    wait "$API_PID" 2>/dev/null || true
  fi
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT

require_cmd CA5-EX1 docker
require_cmd CA5-EX1 curl
require_cmd CA5-EX1 jq
require_cmd CA5-EX1 uv
require_cmd CA5-EX1 python3
require_file CA5-EX1 "$COMPOSE_FILE"
require_file CA5-EX1 "$ROOT_DIR/scripts/token-dev.py"
require_dir CA5-EX1 "$ROOT_DIR/backend"
load_env CA5-EX1

[[ "$QA_PROXY" == "1" ]] || dc_env up -d --wait --wait-timeout 180 >/dev/null || fail CA5-EX1 "infra não subiu"

# CA5-PYTEST (Ajuste CA-5 3a): testes sem mock de identidade (exp passado, iss, aud, alg none, HS256)
if ! (cd "$ROOT_DIR/backend" && uv run pytest tests/identidade/); then
  fail CA5-EX1 "pytest tests/identidade/ falhou"
fi
pass CA5-PYTEST "suíte tests/identidade/ (JWKS local sem mock) passou"

if [[ -z "$(port_pid $API_PORT)" ]]; then
  (cd "$ROOT_DIR/backend" && exec uv run uvicorn app.main:app --port $API_PORT >"$TMP_DIR/api.log" 2>&1) &
  API_PID=$!
  STARTED_API=1
  wait_http_200 "http://localhost:$API_PORT/health/live" 20 || fail CA5-EX1 "API não subiu na porta $API_PORT"
fi

call_me() {
  local out_file="$1"
  shift
  curl -s -o "$out_file" -w '%{http_code}' --max-time 5 "$@" "http://localhost:$API_PORT/api/me" || true
}

assert_401_envelope() {
  local exemplo="$1" code="$2" file="$3" expected_codigo="$4"
  [[ "$code" == "401" ]] || fail "$exemplo" "esperado HTTP 401, obtido $code ($(cat "$file"))"
  jq -e --arg c "$expected_codigo" '
    .codigo == $c
    and (.mensagem | type == "string" and length > 0)
    and (.trace_id | type == "string" and test("^[0-9a-f]{32}$"))
  ' "$file" >/dev/null 2>&1 || fail "$exemplo" "envelope de erro 401 inválido: $(cat "$file")"
}

# CA5-EX1: sem Authorization -> 401 nao_autenticado
C_NOAUTH="$(call_me "$TMP_DIR/noauth.json")"
assert_401_envelope CA5-EX1 "$C_NOAUTH" "$TMP_DIR/noauth.json" "nao_autenticado"
pass CA5-EX1 "sem header Authorization retorna 401 nao_autenticado"

# CA5-EX2: token real do Keycloak do compose -> 200 com sub, usuario e papeis
TOKEN_DEV="$(python3 "$ROOT_DIR/scripts/token-dev.py")" || fail CA5-EX2 "scripts/token-dev.py falhou"
[[ -n "$TOKEN_DEV" ]] || fail CA5-EX2 "token vazio retornado por token-dev.py"

C_OK="$(call_me "$TMP_DIR/ok.json" -H "Authorization: Bearer $TOKEN_DEV")"
[[ "$C_OK" == "200" ]] || fail CA5-EX2 "token real retornou HTTP $C_OK ($(cat "$TMP_DIR/ok.json"))"

EXPECTED_SUB="$(decode_jwt_payload "$TOKEN_DEV" | jq -r '.sub')"
jq -e --arg sub "$EXPECTED_SUB" --arg usr "${KEYCLOAK_DEV_USUARIO:-}" '
  .sub == $sub
  and .usuario == $usr
  and (.papeis | type == "array")
  and (.nome | type == "string" and length > 0)
  and has("organizacao_id")
' "$TMP_DIR/ok.json" >/dev/null 2>&1 || fail CA5-EX2 "corpo de /api/me inesperado: $(cat "$TMP_DIR/ok.json")"
pass CA5-EX2 "token real do Keycloak aceito com claims corretas"

# CA5-EX3: 1 caractere da assinatura trocado -> 401
TOKEN_TAMPERED="$(python3 -c '
import sys
t = sys.argv[1]
last = "A" if t[-1] != "A" else "B"
print(t[:-1] + last)
' "$TOKEN_DEV")"
C_TAMP="$(call_me "$TMP_DIR/tamp.json" -H "Authorization: Bearer $TOKEN_TAMPERED")"
assert_401_envelope CA5-EX3 "$C_TAMP" "$TMP_DIR/tamp.json" "token_invalido"
pass CA5-EX3 "assinatura adulterada recusada com 401"

# CA5-EX4: token de outro client sem audience mapper (account-console) -> 401
TOKEN_OTHER_CLIENT="$(python3 "$ROOT_DIR/scripts/token-dev.py" --client account-console --redirect-uri "http://localhost:8190/realms/pampasentinel/account/")" \
  || fail CA5-EX4 "falha ao obter token do client account-console"
C_AUD="$(call_me "$TMP_DIR/aud.json" -H "Authorization: Bearer $TOKEN_OTHER_CLIENT")"
assert_401_envelope CA5-EX4 "$C_AUD" "$TMP_DIR/aud.json" "token_invalido"
pass CA5-EX4 "token sem audience pampasentinel-api recusado com 401"

# Gera tokens adversariais via backend/.venv (PyJWT + cryptography) para testar contra API real
JWKS_JSON="$(curl -sf --max-time 5 "${OIDC_JWKS_URL:-http://localhost:8190/realms/pampasentinel/protocol/openid-connect/certs}")" \
  || fail CA5-EX5 "falha ao ler JWKS do Keycloak"

readarray -t FORGED_TOKENS < <(cd "$ROOT_DIR/backend" && uv run python -c '
import base64, hashlib, hmac, json, sys, time
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization

jwks = json.loads(sys.argv[1])
issuer = sys.argv[2]
aud = sys.argv[3]
now = int(time.time())
key_entry = next(k for k in jwks["keys"] if k.get("kty") == "RSA")
kid = key_entry["kid"]
pub_key = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(key_entry))
pub_pem = pub_key.public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)

priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
base_claims = {"sub": "u-forged", "preferred_username": "forged", "iss": issuer, "aud": aud, "iat": now, "exp": now + 300}

# 0: chave RSA em memoria (iss/aud corretos, kid do realm)
t_rsa = jwt.encode(base_claims, priv, algorithm="RS256", headers={"kid": kid})
# 1: iss errado (com chave RSA em memoria)
t_iss = jwt.encode({**base_claims, "iss": issuer.rsplit("/", 1)[0] + "/master"}, priv, algorithm="RS256", headers={"kid": kid})
# 2: alg none
def b64(obj):
    return base64.urlsafe_b64encode(json.dumps(obj, separators=(",", ":")).encode()).rstrip(b"=").decode()
t_none = b64({"alg": "none", "typ": "JWT"}) + "." + b64(base_claims) + "."
# 3: HS256 assinado com a chave publica PEM do realm
# montado à mão: o PyJWT atual recusa assinar HS256 com chave pública (é o ataque que o CA-5 simula)
hs_cab = b64({"alg": "HS256", "typ": "JWT", "kid": kid})
hs_msg = hs_cab + "." + b64(base_claims)
hs_pub = pub_pem if isinstance(pub_pem, bytes) else pub_pem.encode()
hs_sig = base64.urlsafe_b64encode(hmac.new(hs_pub, hs_msg.encode(), hashlib.sha256).digest()).rstrip(b"=").decode()
t_hs = hs_msg + "." + hs_sig
# 4: kid desconhecido
t_kid = jwt.encode(base_claims, priv, algorithm="RS256", headers={"kid": "kid-inexistente-999"})

for tok in (t_rsa, t_iss, t_none, t_hs, t_kid):
    print(tok)
' "$JWKS_JSON" "${OIDC_ISSUER:-http://localhost:8190/realms/pampasentinel}" "${OIDC_AUDIENCE:-pampasentinel-api}")

[[ "${#FORGED_TOKENS[@]}" -eq 5 ]] || fail CA5-EX5 "falha ao gerar tokens adversariais"

C_RSA="$(call_me "$TMP_DIR/rsa.json" -H "Authorization: Bearer ${FORGED_TOKENS[0]}")"
assert_401_envelope CA5-EX5 "$C_RSA" "$TMP_DIR/rsa.json" "token_invalido"

C_ISS="$(call_me "$TMP_DIR/iss.json" -H "Authorization: Bearer ${FORGED_TOKENS[1]}")"
assert_401_envelope CA5-EX6 "$C_ISS" "$TMP_DIR/iss.json" "token_invalido"

C_NONE="$(call_me "$TMP_DIR/none.json" -H "Authorization: Bearer ${FORGED_TOKENS[2]}")"
assert_401_envelope CA5-EX7 "$C_NONE" "$TMP_DIR/none.json" "token_invalido"

C_HS="$(call_me "$TMP_DIR/hs.json" -H "Authorization: Bearer ${FORGED_TOKENS[3]}")"
assert_401_envelope CA5-EX7 "$C_HS" "$TMP_DIR/hs.json" "token_invalido"
pass CA5-EX5 "chave RSA estranha, iss errado, alg none e HS256 recusados com 401"

# CA5-ADV1: Basic, Bearer sem token e token malformado -> 401, nunca 500
C_BASIC="$(call_me "$TMP_DIR/basic.json" -H "Authorization: Basic dXNlcjpwYXNz")"
assert_401_envelope CA5-ADV1 "$C_BASIC" "$TMP_DIR/basic.json" "nao_autenticado"

C_EMPTY_B="$(call_me "$TMP_DIR/empty_b.json" -H "Authorization: Bearer ")"
assert_401_envelope CA5-ADV1 "$C_EMPTY_B" "$TMP_DIR/empty_b.json" "nao_autenticado"

C_ABC="$(call_me "$TMP_DIR/abc.json" -H "Authorization: Bearer abc")"
assert_401_envelope CA5-ADV1 "$C_ABC" "$TMP_DIR/abc.json" "token_invalido"

C_KID="$(call_me "$TMP_DIR/kid.json" -H "Authorization: Bearer ${FORGED_TOKENS[4]}")"
assert_401_envelope CA5-ADV2 "$C_KID" "$TMP_DIR/kid.json" "token_invalido"
pass CA5-ADV1 "headers malformados e kid desconhecido retornam 401 sem 500"

# CA5-ADV3: Keycloak parado com JWKS em cache -> token válido segue 200; kid desconhecido -> 401
KC_CID="$(dc ps -aq keycloak)"
printf '[INFO] keycloak antes da parada: container=%s estado=%s StartedAt=%s\n' "${KC_CID:0:12}" \
  "$(docker inspect -f '{{.State.Status}}' "$KC_CID" 2>/dev/null)" "$(docker inspect -f '{{.State.StartedAt}}' "$KC_CID" 2>/dev/null)"
dep_down keycloak || fail CA5-ADV3 "falha ao parar keycloak"
if [[ "$QA_PROXY" == "1" ]]; then
  printf '[INFO] modo proxy (QA_PROXY=1): quem caiu foi o proxy do QA, não o container\n'
else
  KC_ESTADO="$(docker inspect -f '{{.State.Status}}' "$KC_CID" 2>/dev/null)"
  KC_JWKS_CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 3 "${OIDC_JWKS_URL:-http://localhost:8190/realms/pampasentinel/protocol/openid-connect/certs}" || true)"
  printf '[INFO] keycloak parado de verdade: estado=%s, GET do JWKS no Keycloak=%s (000 = sem resposta)\n' "$KC_ESTADO" "$KC_JWKS_CODE"
  [[ "$KC_ESTADO" == "exited" && "$KC_JWKS_CODE" == "000" ]] || fail CA5-ADV3 "o Keycloak não parou de verdade (estado=$KC_ESTADO, jwks=$KC_JWKS_CODE)"
fi
C_CACHED="$(call_me "$TMP_DIR/cached.json" -H "Authorization: Bearer $TOKEN_DEV")"
[[ "$C_CACHED" == "200" ]] || fail CA5-ADV3 "com keycloak parado e JWKS em cache, token válido retornou $C_CACHED (esperado 200)"

C_KID_OFF="$(call_me "$TMP_DIR/kid_off.json" -H "Authorization: Bearer ${FORGED_TOKENS[4]}")"
assert_401_envelope CA5-ADV3 "$C_KID_OFF" "$TMP_DIR/kid_off.json" "token_invalido"

printf '[INFO] com o Keycloak parado: token em cache=%s, kid desconhecido=%s\n' "$C_CACHED" "$C_KID_OFF"
dep_up keycloak || fail CA5-ADV3 "falha ao religar keycloak"
printf '[INFO] keycloak religado: estado=%s\n' "$(docker inspect -f '{{.State.Status}}/{{.State.Health.Status}}' "$(dc ps -aq keycloak)" 2>/dev/null)"
pass CA5-ADV3 "JWKS em cache mantém 200 e kid desconhecido dá 401 com Keycloak parado"

# CA5-CORS (Ajuste CA-5 11): OPTIONS /api/me
CORS_OK_HDR="$(curl -s -D - -o /dev/null -X OPTIONS \
  -H "Origin: http://localhost:5173" \
  -H "Access-Control-Request-Method: GET" \
  -H "Access-Control-Request-Headers: Authorization" \
  "http://localhost:$API_PORT/api/me" | tr -d '\r')"
if ! printf '%s\n' "$CORS_OK_HDR" | grep -qi '^access-control-allow-origin: http://localhost:5173$'; then
  fail CA5-CORS "CORS para http://localhost:5173 não retornou Access-Control-Allow-Origin esperado"
fi

CORS_BAD_HDR="$(curl -s -D - -o /dev/null -X OPTIONS \
  -H "Origin: http://evil.example" \
  -H "Access-Control-Request-Method: GET" \
  "http://localhost:$API_PORT/api/me" | tr -d '\r')"
if printf '%s\n' "$CORS_BAD_HDR" | grep -qi '^access-control-allow-origin:'; then
  fail CA5-CORS "CORS vazou Access-Control-Allow-Origin para http://evil.example"
fi
pass CA5-CORS "preflight CORS aceita http://localhost:5173 e bloqueia http://evil.example"
