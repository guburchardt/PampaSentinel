#!/usr/bin/env bash
# Janela do compose isolado nas portas da SPEC (5442, 5682/15682, 6390, 8190), para as provas que o compose do Ground
# (infra de dev em uso) não deve sofrer: primeiro boot com volumes novos (CA-1), parada real do Keycloak (CA-5 A3), conta
# sem nome pelo Keycloak (CA-6), conexões e retry com o RabbitMQ parado de verdade (CA-7) e o vermelho do próprio
# qa/ca-1.sh (mutante em cópia). Uso: bash qa/janela-isolada.sh <pasta de logs>
#
# Ordem: `down` do compose do Ground (sem -v: os volumes ficam), projeto isolado com volumes novos nas mesmas portas, as
# provas, `down` do isolado (volumes dele ficam) e o compose do Ground de volta, healthy. O Ground volta mesmo se uma
# prova falhar. Segura a fila de jobs pesados (flock) e o teto de memória pela chamada de fora:
#   flock -w 2700 ~/.cache/maestri-pesado.lock systemd-run --user --scope -q -p MemoryMax=8G -p MemorySwapMax=0 \
#     env QA_FILA_JA_TOMADA=1 bash qa/janela-isolada.sh <pasta>

source "$(dirname "$0")/_lib.sh"
export NO_PROXY=localhost,127.0.0.1 QA_FILA_JA_TOMADA=1
cd "$ROOT_DIR" || exit 1

DEP="${1:?uso: janela-isolada.sh <pasta de logs>}"
mkdir -p "$DEP/capturas"
PROJ="pampasentinel_iso$(date +%H%M%S)"
GROUND_FORA=0
ISO_NO_AR=0
TMP_MUTANTE=""
RESULTADOS=()

log() { printf '[%s] %s\n' "$(date +%T)" "$*" | tee -a "$DEP/janela.log"; }
estado_ground() {
  {
    dc ps -a --format '{{.Service}} {{.State}} {{.Health}}'
    for svc in postgres rabbitmq redis keycloak; do
      cid="$(dc ps -aq "$svc" 2>/dev/null)"
      [[ -n "$cid" ]] && printf '%s StartedAt=%s\n' "$svc" "$(docker inspect -f '{{.State.StartedAt}}' "$cid")"
    done
    docker volume ls --format '{{.Name}}' | grep '^pampasentinel_' | sort
    printf 'API 8040 /health/ready: %s\n' "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://localhost:8040/health/ready || true)"
  } 2>&1
}

subir_ground() {
  log "Ground: up --wait"
  (unset COMPOSE_PROJECT_NAME; dc_env up -d --wait --wait-timeout 180) >>"$DEP/janela.log" 2>&1
}

restaurar() {
  local rc=$?
  trap - EXIT
  [[ -n "$TMP_MUTANTE" ]] && rm -rf "$TMP_MUTANTE"
  if (( ISO_NO_AR )); then
    log "isolado ($PROJ): down (volumes ficam)"
    COMPOSE_PROJECT_NAME="$PROJ" dc_env --profile obs down >>"$DEP/janela.log" 2>&1 || true
  fi
  if (( GROUND_FORA )); then
    subir_ground || log "ATENÇÃO: o compose do Ground não voltou healthy"
    GROUND_FORA=0
    sleep 15
    estado_ground >"$DEP/estado-ground-depois.txt"
    tee -a "$DEP/janela.log" <"$DEP/estado-ground-depois.txt"
  fi
  exit "$rc"
}
trap restaurar EXIT

rodar() {
  local nome="$1"
  shift
  log "== $nome"
  local rc=0
  "$@" >"$DEP/$nome.log" 2>&1 || rc=$?
  log "== $nome: saída $rc ($(grep -c '^\[PASS\]' "$DEP/$nome.log") PASS, $(grep -c '^\[FAIL\]' "$DEP/$nome.log") FAIL)"
  RESULTADOS+=("$nome=$rc")
  return 0
}

load_env JANELA
pgrep -f '[a]pp\.worker' >/dev/null 2>&1 && fail JANELA "já existe app.worker rodando"
[[ -z "$(port_pid 8140)" ]] || fail JANELA "porta 8140 ocupada"

log "estado do Ground antes (estado-ground-antes.txt)"
estado_ground >"$DEP/estado-ground-antes.txt"
cat "$DEP/estado-ground-antes.txt" | tee -a "$DEP/janela.log"
free -m | sed -n 2p | tee -a "$DEP/janela.log"

log "Ground: down (sem -v)"
GROUND_FORA=1
(unset COMPOSE_PROJECT_NAME; dc_env --profile obs down) >>"$DEP/janela.log" 2>&1 || fail JANELA "down do Ground falhou"
for porta in 5442 5682 15682 6390 8190; do
  wait_port_free "$porta" 15 || fail JANELA "porta $porta não ficou livre depois do down do Ground"
done
log "portas 5442 5682 15682 6390 8190 livres"

export COMPOSE_PROJECT_NAME="$PROJ"
[[ -z "$(docker volume ls -q --filter "name=^${PROJ}_")" ]] || fail JANELA "já existem volumes de $PROJ"

# --- CA-1: primeiro boot com volumes novos, o comando da SPEC, nas portas da SPEC
{
  log "CA-1 boot do zero: projeto $PROJ, volumes novos: $(docker volume ls -q --filter "name=^${PROJ}_" | wc -l) existentes antes"
  ISO_NO_AR=1
  T0="$(date +%s.%N)"
  UP_RC=0
  docker compose --env-file .env -f infra/compose.yml up -d --wait --wait-timeout 180 || UP_RC=$?
  T1="$(date +%s.%N)"
  printf 'up_exit=%s up_wait_s=%.2f\n' "$UP_RC" "$(python3 -c "print($T1 - $T0)")"
  dc ps --format '{{.Service}} {{.Health}}'
  for par in "postgres 5432" "rabbitmq 5672" "rabbitmq 15672" "redis 6379" "keycloak 8080"; do
    printf 'port %s -> %s\n' "$par" "$(dc port $par)"
  done
  printf 'well-known: %s\n' "$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8190/realms/pampasentinel/.well-known/openid-configuration)"
  printf 'volumes novos do projeto:\n'
  docker volume ls -q --filter "name=^${PROJ}_"
} >"$DEP/ca-1-boot-isolado.log" 2>&1
cat "$DEP/ca-1-boot-isolado.log" | tee -a "$DEP/janela.log"

rodar ca-1 bash qa/ca-1.sh
rodar ca-5 env QA_API_PORT=8140 bash qa/ca-5.sh
rodar ca-6-nome-vazio env QA_KEYCLOAK_DE_TESTE=1 QA_API_PORT=8140 QA_CAPTURAS="$DEP/capturas" bash qa/ca-6-nome-vazio.sh
rodar ca-7 env QA_API_PORT=8140 bash qa/ca-7.sh

# --- vermelho do próprio ca-1.sh: cópia com a senha de admin do Keycloak tendo valor padrão (:- em vez de :?)
TMP_MUTANTE="$(mktemp -d)"
cp -a infra qa "$TMP_MUTANTE/"
cp .env "$TMP_MUTANTE/.env"
sed -i -E 's/\$\{KEYCLOAK_ADMIN_SENHA:\?[^}]*\}/${KEYCLOAK_ADMIN_SENHA:-admin}/' "$TMP_MUTANTE/infra/compose.servicos.yml"
{ printf 'diff entre o compose do HEAD e o mutante:\n'; diff infra/compose.servicos.yml "$TMP_MUTANTE/infra/compose.servicos.yml" || true; } >"$DEP/ca-1-vermelho-diff.txt"
cat "$DEP/ca-1-vermelho-diff.txt" | tee -a "$DEP/janela.log"
rodar ca-1-vermelho bash "$TMP_MUTANTE/qa/ca-1.sh"
rm -rf "$TMP_MUTANTE"
TMP_MUTANTE=""

log "resultados: ${RESULTADOS[*]}"
printf '%s\n' "${RESULTADOS[@]}" >"$DEP/resultados.txt"
