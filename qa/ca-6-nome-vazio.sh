#!/usr/bin/env bash
# Aceitação CA-6 / Q-CA6-1 — conta sem `name`: Keycloak -> /api/me -> cabeçalho do app (ca-6-nome-vazio.spec.cjs).
# Roda contra um Keycloak DE TESTE na 8190 (o spec relaxa o perfil de usuário do realm e o restaura): não rode no Keycloak
# do compose de dev em uso. A API de teste sobe em QA_API_PORT (8140), o front é o da 5173.
# QA_CAPTURAS=<pasta> guarda a captura e o JSON da conta.

source "$(dirname "$0")/_lib.sh"
export NO_PROXY=localhost,127.0.0.1

TMP_DIR="$(mktemp -d)"
API_PID=""
cleanup() {
  if [[ -n "$API_PID" ]]; then
    kill -TERM "$API_PID" 2>/dev/null || true
    wait "$API_PID" 2>/dev/null || true
  fi
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT

[[ "${QA_KEYCLOAK_DE_TESTE:-0}" == "1" ]] || fail CA6-NOME "defina QA_KEYCLOAK_DE_TESTE=1: o teste altera o perfil de usuário do realm (e o restaura)"
require_cmd CA6-NOME pnpm
require_dir CA6-NOME "$ROOT_DIR/frontend"
load_env CA6-NOME
[[ -z "$(port_pid "$API_PORT")" ]] || fail CA6-NOME "porta $API_PORT ocupada; use QA_API_PORT"
wait_http_200 "http://localhost:5173/" 5 || fail CA6-NOME "front (5173) fora do ar"
wait_http_200 "http://localhost:8190/realms/pampasentinel/.well-known/openid-configuration" 5 || fail CA6-NOME "Keycloak (8190) fora do ar"

(cd "$ROOT_DIR/backend" && exec uv run uvicorn app.main:app --port "$API_PORT" >"$TMP_DIR/api.log" 2>&1) &
API_PID=$!
wait_http_200 "http://localhost:$API_PORT/health/live" 20 || fail CA6-NOME "API de teste não subiu na porta $API_PORT"

# QA_FILA_JA_TOMADA=1: quem chama já segura a fila de jobs pesados (flock) e o teto de memória (janela-isolada.sh).
FILA=(flock -w 2700 ~/.cache/maestri-pesado.lock "${LIMITE_MEMORIA[@]}")
[[ "${QA_FILA_JA_TOMADA:-0}" == "1" ]] && FILA=()
QA_API_PORT="$API_PORT" "${FILA[@]}" \
  bash -c "cd '$ROOT_DIR/frontend' && NODE_PATH=\$PWD/node_modules pnpm exec playwright test -c ../qa/ca-6-nome-vazio.config.cjs" \
  || fail CA6-NOME "spec qa/ca-6-nome-vazio.spec.cjs falhou"
pass CA6-NOME "conta sem name: Keycloak, /api/me e cabeçalho mostram o nome de usuário"
