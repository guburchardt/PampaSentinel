#!/usr/bin/env bash
# Aceitação CA-1 — Infra sobe saudável

source "$(dirname "$0")/_lib.sh"

TMP_DIRS=()
LISTENER_PID=""
STOPPED_PG=0

cleanup() {
  if [[ -n "$LISTENER_PID" ]]; then
    kill "$LISTENER_PID" 2>/dev/null || true
    wait "$LISTENER_PID" 2>/dev/null || true
  fi
  if (( STOPPED_PG == 1 )) && [[ -f "$COMPOSE_FILE" ]]; then
    dc_env up -d --force-recreate --wait --wait-timeout 180 postgres >/dev/null 2>&1 || true
  fi
  for d in "${TMP_DIRS[@]:-}"; do
    [[ -n "$d" ]] && rm -rf "$d"
  done
}
trap cleanup EXIT

require_cmd CA1-EX1 docker
require_cmd CA1-EX1 curl
require_cmd CA1-EX1 python3
require_file CA1-EX1 "$COMPOSE_FILE"
load_env CA1-EX1

# CA1-EX1: up --wait --wait-timeout 180, ps healthy, portas
if ! dc_env up -d --wait --wait-timeout 180; then
  fail CA1-EX1 "docker compose up -d --wait --wait-timeout 180 falhou"
fi

PS_OUT="$(dc ps --format '{{.Service}} {{.Health}}')"
for svc in postgres rabbitmq redis keycloak; do
  if ! printf '%s\n' "$PS_OUT" | grep -qx "${svc} healthy"; then
    fail CA1-EX1 "serviço $svc não está healthy em docker compose ps ($PS_OUT)"
  fi
done

check_port() {
  local svc="$1" internal="$2" expected="$3"
  local mapped
  mapped="$(dc port "$svc" "$internal" 2>/dev/null || true)"
  [[ "$mapped" == "127.0.0.1:${expected}" ]] || fail CA1-EX1 "$svc:$internal publicado em '$mapped', esperado 127.0.0.1:${expected}"
}
check_port postgres 5432 5442
check_port rabbitmq 5672 5682
check_port rabbitmq 15672 15682
check_port redis 6379 6390
check_port keycloak 8080 8190
pass CA1-EX1 "4 serviços healthy nas portas esperadas em 127.0.0.1"

# CA1-EX2: realm pampasentinel importado
CODE="$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8190/realms/pampasentinel/.well-known/openid-configuration || true)"
[[ "$CODE" == "200" ]] || fail CA1-EX2 "well-known do realm pampasentinel retornou HTTP $CODE (esperado 200)"
pass CA1-EX2 "realm pampasentinel importado (HTTP 200)"

# CA1-EX3: segundo up é idempotente (nenhum container recriado)
declare -A STARTED_BEFORE
for svc in postgres rabbitmq redis keycloak; do
  cid="$(dc ps -q "$svc")"
  [[ -n "$cid" ]] || fail CA1-EX3 "container de $svc não encontrado"
  STARTED_BEFORE["$svc"]="$(docker inspect -f '{{.State.StartedAt}}' "$cid")"
done

dc_env up -d --wait --wait-timeout 180 || fail CA1-EX3 "segundo up falhou"

for svc in postgres rabbitmq redis keycloak; do
  cid="$(dc ps -q "$svc")"
  after="$(docker inspect -f '{{.State.StartedAt}}' "$cid")"
  [[ "${STARTED_BEFORE[$svc]}" == "$after" ]] || fail CA1-EX3 "container $svc foi recriado no segundo up"
done
pass CA1-EX3 "segundo up idempotente sem recriar containers"

# CA1-ADV1: cada senha obrigatória vazia ou ausente no .env falha nomeando a variável, sem criar container (D19).
# O load_env exporta o .env no shell, e o shell vence o arquivo na interpolação: o up roda sem a variável exportada.
# Projeto próprio e porta de host efêmera na cópia: se o compose aceitar, o up não disputa porta com a infra de dev.
for var in KEYCLOAK_ADMIN_SENHA KEYCLOAK_DEV_SENHA DB_ADMIN_SENHA RABBITMQ_SENHA REDIS_SENHA; do
  for caso in vazia ausente; do
    TMP_ADV1="$(mktemp -d)"
    TMP_DIRS+=("$TMP_ADV1")
    cp -a "$ROOT_DIR/infra" "$TMP_ADV1/infra"
    sed -i -E 's/"127\.0\.0\.1:.*:([0-9]+)"$/"127.0.0.1::\1"/' "$TMP_ADV1/infra/compose.servicos.yml"
    grep -v "^$var=" "$ENV_FILE" > "$TMP_ADV1/.env"
    [[ "$caso" == vazia ]] && printf '%s=\n' "$var" >> "$TMP_ADV1/.env"
    projeto="pampasentinel_ca1_adv1_${caso}_${var,,}"

    ADV1_RC=0
    ADV1_OUT="$(env -u "$var" docker compose -p "$projeto" --env-file "$TMP_ADV1/.env" \
      -f "$TMP_ADV1/infra/compose.yml" up -d 2>&1)" || ADV1_RC=$?
    criados="$(docker ps -aq --filter "label=com.docker.compose.project=$projeto")"
    docker compose -p "$projeto" -f "$TMP_ADV1/infra/compose.yml" down -v >/dev/null 2>&1 || true
    (( ADV1_RC != 0 )) || fail CA1-ADV1 "compose up com $var $caso saiu com 0"
    [[ -z "$criados" ]] || fail CA1-ADV1 "$var $caso: container criado antes da recusa"
    grep -q "$var" <<<"$ADV1_OUT" || fail CA1-ADV1 "$var $caso: erro não nomeou a variável: $ADV1_OUT"
    pass CA1-ADV1 "$var $caso recusada nomeando a variável, 0 containers"
  done
done

# CA1-ADV2: porta 5442 ocupada faz up falhar citando 5442 sem fallback
printf '[INFO] %s parando postgres\n' "$(date +%T)"
dc stop postgres >/dev/null
STOPPED_PG=1
wait_port_free 5442 15 || fail CA1-ADV2 "porta 5442 não ficou livre após stop postgres"

python3 -c '
import socket, signal, sys, time
s = socket.socket()
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind(("127.0.0.1", 5442))
s.listen(1)
signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
while True:
    time.sleep(1)
' &
LISTENER_PID=$!
sleep 0.5

ADV2_OUT="$(dc_env up -d postgres 2>&1)" && {
  fail CA1-ADV2 "compose up postgres com porta 5442 ocupada saiu com 0"
}
if ! printf '%s' "$ADV2_OUT" | grep -q '5442'; then
  fail CA1-ADV2 "erro com porta 5442 ocupada não citou 5442: $ADV2_OUT"
fi
kill "$LISTENER_PID" 2>/dev/null || true
wait "$LISTENER_PID" 2>/dev/null || true
LISTENER_PID=""
# O start que falhou na porta deixa o container sem rede (QA-R1-C-1): o up seguinte sai 0 sem publicar a 5442.
dc_env up -d --force-recreate --wait --wait-timeout 180 postgres >/dev/null || fail CA1-ADV2 "falha ao religar postgres após teste da porta"
check_port postgres 5432 5442
STOPPED_PG=0
printf '[INFO] %s postgres healthy de novo\n' "$(date +%T)"
pass CA1-ADV2 "porta 5442 ocupada falha citando 5442 sem fallback"

# CA1-ADV3: senhas do .env não aparecem no repositório rastreado
[[ -n "${KEYCLOAK_DEV_SENHA:-}" ]] || fail CA1-ADV3 "KEYCLOAK_DEV_SENHA vazia no .env"
for var in KEYCLOAK_DEV_SENHA KEYCLOAK_ADMIN_SENHA DB_ADMIN_SENHA DB_APP_SENHA RABBITMQ_SENHA REDIS_SENHA GRAFANA_ADMIN_SENHA; do
  val="${!var:-}"
  if [[ -n "$val" ]]; then
    if git -C "$ROOT_DIR" grep -qF -- "$val"; then
      fail CA1-ADV3 "valor de $var encontrado no repositório via git grep"
    fi
  fi
done
pass CA1-ADV3 "nenhuma senha do .env encontrada no repositório"
