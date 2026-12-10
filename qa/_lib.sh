#!/usr/bin/env bash
# Utilitários comuns dos scripts de aceitação da Rodada 1.

set -uo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE_FILE="$ROOT_DIR/infra/compose.yml"
ENV_FILE="$ROOT_DIR/.env"
LIMITE_MEMORIA=()
if systemctl --user show-environment >/dev/null 2>&1; then
  LIMITE_MEMORIA=(systemd-run --user --scope -q -p MemoryMax=8G -p MemorySwapMax=0)
fi

# Porta da API de quem roda (a 8040 é do Servidor API). QA_PROXY=1: as dependências passam por proxies
# do QA (qa/proxy_tcp.py) e quem cai é o proxy, nunca o container do compose compartilhado.
API_PORT="${QA_API_PORT:-8040}"
QA_PROXY="${QA_PROXY:-0}"
QA_PX_DIR="${QA_PX_DIR:-/tmp/qa-px-$$}"
declare -A PX_LOCAL=([postgres]=5443 [redis]=6391 [rabbitmq]=5683 [keycloak]=8191)
declare -A PX_DESTINO=([postgres]=5442 [redis]=6390 [rabbitmq]=5682 [keycloak]=8190)

fail() {
  local exemplo="$1"
  shift
  printf '[FAIL] %s: %s\n' "$exemplo" "$*" >&2
  exit 1
}

pass() {
  local exemplo="$1"
  shift
  printf '[PASS] %s: %s\n' "$exemplo" "$*"
}

require_cmd() {
  local exemplo="$1"
  local cmd="$2"
  command -v "$cmd" >/dev/null 2>&1 || fail "$exemplo" "comando obrigatório ausente: $cmd"
}

require_file() {
  local exemplo="$1"
  local path="$2"
  [[ -f "$path" ]] || fail "$exemplo" "arquivo obrigatório ausente: ${path#"$ROOT_DIR/"}"
}

require_dir() {
  local exemplo="$1"
  local path="$2"
  [[ -d "$path" ]] || fail "$exemplo" "diretório obrigatório ausente: ${path#"$ROOT_DIR/"}"
}

load_env() {
  local exemplo="$1"
  require_file "$exemplo" "$ENV_FILE"
  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a
  if [[ "$QA_PROXY" == "1" ]]; then
    export DB_PORTA="${PX_LOCAL[postgres]}" REDIS_PORTA="${PX_LOCAL[redis]}" RABBITMQ_PORTA="${PX_LOCAL[rabbitmq]}"
    export OIDC_JWKS_URL="${OIDC_JWKS_URL/:${PX_DESTINO[keycloak]}\//:${PX_LOCAL[keycloak]}/}"
    local svc
    for svc in postgres redis rabbitmq keycloak; do dep_up "$svc"; done
  fi
}

# Dependência fora, travada e de volta. Sem proxy, é o container do compose.
_px_parar() {
  local pid_file="$QA_PX_DIR/$1.pid"
  if [[ -f "$pid_file" ]]; then
    kill -TERM "$(cat "$pid_file")" 2>/dev/null || true
    wait "$(cat "$pid_file")" 2>/dev/null || true
    rm -f "$pid_file"
  fi
}

_px_subir() {
  local svc="$1" modo="${2:-}"
  mkdir -p "$QA_PX_DIR"
  _px_parar "$svc"
  python3 "$ROOT_DIR/qa/proxy_tcp.py" "${PX_LOCAL[$svc]}" 127.0.0.1 "${PX_DESTINO[$svc]}" $modo &
  echo $! >"$QA_PX_DIR/$svc.pid"
  local i
  for i in $(seq 1 50); do
    (exec 3<>"/dev/tcp/127.0.0.1/${PX_LOCAL[$svc]}") 2>/dev/null && return 0
    sleep 0.1
  done
  return 1
}

dep_down() { local s; for s in "$@"; do if [[ "$QA_PROXY" == "1" ]]; then _px_parar "$s"; else dc stop "$s" >/dev/null; fi; done; }
dep_up() { local s; for s in "$@"; do if [[ "$QA_PROXY" == "1" ]]; then _px_subir "$s"; else dc_env up -d --wait --wait-timeout 180 "$s" >/dev/null; fi; done; }
dep_hang() { if [[ "$QA_PROXY" == "1" ]]; then _px_subir "$1" travado; else dc pause "$1" >/dev/null; fi; }
dep_unhang() { if [[ "$QA_PROXY" == "1" ]]; then _px_subir "$1"; else dc unpause "$1" >/dev/null; fi; }
dep_restore_all() {
  if [[ "$QA_PROXY" == "1" ]]; then
    local s
    for s in postgres redis rabbitmq keycloak; do _px_parar "$s"; done
    rm -rf "$QA_PX_DIR"
  elif [[ -f "$COMPOSE_FILE" ]]; then
    dc unpause postgres rabbitmq redis >/dev/null 2>&1 || true
    dc_env up -d --wait --wait-timeout 180 >/dev/null 2>&1 || true
  fi
}

dc() {
  docker compose -f "$COMPOSE_FILE" "$@"
}

dc_env() {
  docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" "$@"
}

pg_exec() {
  local db="$1"
  local sql="$2"
  dc exec -T postgres psql -U pampa_admin -d "$db" -v ON_ERROR_STOP=1 -Atc "$sql"
}

wait_http_200() {
  local url="$1"
  local max_s="${2:-30}"
  local i=0
  while (( i < max_s * 2 )); do
    if [[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 2 "$url" || true)" == "200" ]]; then
      return 0
    fi
    sleep 0.5
    ((i++))
  done
  return 1
}

port_pid() {
  local port="$1"
  ss -ltnp "sport = :$port" 2>/dev/null | sed -n 's/.*pid=\([0-9]\+\).*/\1/p' | head -n1
}

wait_port_free() {
  local port="$1"
  local max_s="${2:-10}"
  local i=0
  while (( i < max_s * 5 )); do
    if [[ -z "$(port_pid "$port")" ]]; then
      return 0
    fi
    sleep 0.2
    ((i++))
  done
  return 1
}

assert_all_json_lines() {
  local exemplo="$1"
  local logfile="$2"
  [[ -s "$logfile" ]] || fail "$exemplo" "arquivo de log vazio: $logfile"
  local lineno=0
  while IFS= read -r line; do
    ((lineno++))
    if ! printf '%s\n' "$line" | jq -e . >/dev/null 2>&1; then
      fail "$exemplo" "linha $lineno não é JSON válido: $line"
    fi
  done < "$logfile"
}

decode_jwt_payload() {
  python3 -c '
import base64, json, sys
tok = sys.argv[1].strip()
parts = tok.split(".")
if len(parts) != 3:
    sys.exit(1)
p = parts[1] + "=" * (-len(parts[1]) % 4)
print(base64.urlsafe_b64decode(p).decode("utf-8"))
' "$1"
}
