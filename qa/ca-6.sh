#!/usr/bin/env bash
# Aceitação CA-6 — Login de ponta a ponta no navegador (aponta para E2E Playwright do Frontend R1-B4)

source "$(dirname "$0")/_lib.sh"

TMP_DIR="$(mktemp -d)"
API_PID=""
STARTED_API=0

cleanup() {
  if (( STARTED_API == 1 )) && [[ -n "$API_PID" ]]; then
    kill -TERM "$API_PID" 2>/dev/null || true
    wait "$API_PID" 2>/dev/null || true
  fi
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT

require_cmd CA6-E2E pnpm
require_cmd CA6-E2E jq
require_cmd CA6-E2E docker
require_dir CA6-E2E "$ROOT_DIR/frontend"
require_file CA6-E2E "$ROOT_DIR/frontend/package.json"
require_file CA6-E2E "$ROOT_DIR/frontend/playwright.config.ts"
require_dir CA6-E2E "$ROOT_DIR/frontend/e2e"
load_env CA6-E2E

if ! jq -e '.scripts.e2e' "$ROOT_DIR/frontend/package.json" >/dev/null 2>&1; then
  fail CA6-E2E "script 'e2e' ausente em frontend/package.json"
fi

# Confere presença de arquivo(s) de teste Playwright em frontend/e2e/
shopt -s nullglob
E2E_FILES=("$ROOT_DIR"/frontend/e2e/*.e2e.ts)
shopt -u nullglob
(( ${#E2E_FILES[@]} > 0 )) || fail CA6-E2E "nenhum arquivo *.e2e.ts encontrado em frontend/e2e/"

# Confere cobertura dos invariantes de storage/cookies/PKCE/a11y nos testes E2E
E2E_SRC="$(cat "${E2E_FILES[@]}")"
for pattern in 'code_challenge_method' 'S256' 'localStorage' 'sessionStorage' '/realms/' 'pt-BR'; do
  if ! printf '%s' "$E2E_SRC" | grep -qF "$pattern"; then
    fail CA6-E2E "E2E em frontend/e2e/ não verifica '$pattern'"
  fi
done

dc_env up -d --wait --wait-timeout 180 >/dev/null || fail CA6-E2E "infra não subiu"

if [[ -z "$(port_pid 8040)" ]]; then
  require_dir CA6-E2E "$ROOT_DIR/backend"
  (cd "$ROOT_DIR/backend" && uv run uvicorn app.main:app --port 8040 >"$TMP_DIR/api.log" 2>&1) &
  API_PID=$!
  STARTED_API=1
  wait_http_200 "http://localhost:8040/health/live" 20 || fail CA6-E2E "API não subiu na porta 8040"
fi

if ! flock ~/.cache/maestri-pesado.lock \
  systemd-run --user --scope -q -p MemoryMax=8G -p MemorySwapMax=0 \
  bash -c "cd '$ROOT_DIR/frontend' && pnpm e2e"; then
  fail CA6-E2E "cd frontend && pnpm e2e falhou"
fi

# Provas do QA (qa/ca-6-extra.spec.cjs). Sem a de senha errada: o E2E acima já gastou a do minuto.
if ! flock ~/.cache/maestri-pesado.lock \
  systemd-run --user --scope -q -p MemoryMax=8G -p MemorySwapMax=0 \
  bash -c "cd '$ROOT_DIR/frontend' && NODE_PATH=\$PWD/node_modules pnpm exec playwright test \
    -c ../qa/ca-6-extra.config.cjs --grep-invert @senha-errada"; then
  fail CA6-EXTRA "provas do QA em qa/ca-6-extra.spec.cjs falharam"
fi

pass CA6-E2E "E2E Playwright do CA-6 passou (PKCE S256, 6 abas, sem token em storage/cookies, logout, a11y)"
