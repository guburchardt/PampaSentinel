#!/usr/bin/env bash
# Aceitação CA-8 — Gates locais limpos e que mordem
# Roda sobre a árvore onde o script está (para julgar o HEAD limpo, rode a partir de um git worktree).
# Não para no primeiro FAIL: cada prova é julgada e o código de saída é 1 se alguma reprovou.
# QA_LOG_DIR=<pasta> guarda os logs de make gates.

source "$(dirname "$0")/_lib.sh"

TMP_BASE="$(mktemp -d)"
TMP_WT="$TMP_BASE/copia"
TMP_OUT="${QA_LOG_DIR:-$TMP_BASE/logs}"
mkdir -p "$TMP_OUT"
REPROVADOS=0

reprovar() {
  local exemplo="$1"
  shift
  printf '[FAIL] %s: %s\n' "$exemplo" "$*" >&2
  REPROVADOS=$((REPROVADOS + 1))
}

remover_copia() {
  [[ -d "$TMP_WT" ]] || return 0
  git -C "$ROOT_DIR" worktree remove --force "$TMP_WT" >/dev/null 2>&1 || rm -rf "$TMP_WT"
}

# Só chama o up se algo não está healthy: de outra pasta, o up recriaria os containers (caminhos dos volumes).
garantir_infra() {
  local estado svc
  estado="$(dc ps --format '{{.Service}} {{.Health}}' 2>/dev/null)"
  for svc in postgres rabbitmq redis keycloak; do
    if ! grep -qx "$svc healthy" <<<"$estado"; then
      dc_env up -d --wait --wait-timeout 180 >/dev/null
      return
    fi
  done
}

cleanup() {
  remover_copia
  rm -rf "$TMP_BASE"
}
trap cleanup EXIT

require_cmd CA8-EX1 make
require_cmd CA8-EX1 docker
require_cmd CA8-EX1 git
require_cmd CA8-EX1 uv
require_cmd CA8-EX1 pnpm
require_file CA8-EX1 "$ROOT_DIR/Makefile"
require_file CA8-EX1 "$ROOT_DIR/backend/pyproject.toml"
require_file CA8-EX1 "$COMPOSE_FILE"
require_file CA8-EX1 "$ENV_FILE"

# Sem load_env: make gates roda como o usuário o roda, sem o .env exportado no shell.
# O estado inicial tem de ser limpo: só assim "git status igual ao de antes" (CA8-ADV3) prova que as mordidas não deixaram
# nada. Para julgar o HEAD, rode de um git worktree do HEAD (o trabalho alheio do Ground fica onde está).
STATUS_BEFORE="$(git -C "$ROOT_DIR" status --porcelain)"
if [[ -n "$STATUS_BEFORE" ]]; then
  fail CA8-EX1 "estado inicial sujo em $ROOT_DIR (rode de um git worktree do HEAD): $(tr '\n' ';' <<<"$STATUS_BEFORE")"
fi
printf '[INFO] estado inicial limpo em %s (HEAD %s)\n' "$ROOT_DIR" "$(git -C "$ROOT_DIR" rev-parse --short HEAD)"

# Garante infra no ar para os testes de integração dos gates
garantir_infra || fail CA8-EX1 "infra não subiu"

# CA8-EX1: make gates no repo limpo sai com 0 e lista os 15 gates com OK
GATES_LOG="$TMP_OUT/gates.log"
GATES_RC=0
"${LIMITE_MEMORIA[@]}" \
  make -C "$ROOT_DIR" gates >"$GATES_LOG" 2>&1 || GATES_RC=$?

EXPECTED_GATES=(
  lint format typecheck testes cobertura import-linter vulture deptry
  knip pip-audit pnpm-audit semgrep gitleaks trivy build
)
grep -E '^\[gate\] [a-z-]+: (OK|FALHOU)$' "$GATES_LOG" || true
for g in "${EXPECTED_GATES[@]}"; do
  grep -qE "^\[gate\] ${g}: (OK|FALHOU)$" "$GATES_LOG" || reprovar CA8-EX1 "gate $g não rodou (sem veredito)"
  grep -qE "^\[gate\] ${g}: OK$" "$GATES_LOG" || reprovar CA8-EX1 "saída não trouxe '[gate] ${g}: OK'"
done
if (( GATES_RC == 0 )); then
  pass CA8-EX1 "make gates saiu com 0"
else
  reprovar CA8-EX1 "make gates saiu com $GATES_RC"
fi

# Confere piso > 0 para todos os 7 pacotes no pyproject.toml
if python3 -c '
import tomllib, sys
cfg = tomllib.load(open(sys.argv[1], "rb"))
cob = cfg.get("tool", {}).get("pampasentinel", {}).get("cobertura", {})
esperados = ["identidade", "plataforma", "ingestao", "dados", "alertas", "conhecimento", "assistente"]
for p in esperados:
    v = cob.get(p)
    assert isinstance(v, (int, float)) and v > 0, f"piso ausente ou <=0 para {p}: {v}"
' "$ROOT_DIR/backend/pyproject.toml"; then
  pass CA8-EX1 "pisos de cobertura > 0 nos 7 pacotes"
else
  reprovar CA8-EX1 "pisos de cobertura de ramos ausentes ou <= 0 em backend/pyproject.toml"
fi

# Cria worktree isolada para os testes de mordida (sem tocar na árvore principal).
# Dependências próprias da cópia: um link para as da árvore deixaria o uv e o pnpm alterá-las.
git -C "$ROOT_DIR" worktree add --detach "$TMP_WT" HEAD >/dev/null 2>&1 \
  || fail CA8-EX2 "falha ao criar git worktree temporária"
ln -s "$ENV_FILE" "$TMP_WT/.env"
(cd "$TMP_WT/backend" && uv sync --locked --quiet) || fail CA8-EX2 "uv sync falhou na cópia"
(cd "$TMP_WT/frontend" && pnpm install --frozen-lockfile --prefer-offline --reporter=silent) \
  || fail CA8-EX2 "pnpm install falhou na cópia"

# CA8-EX2a: mordida do import-linter (domain/ importando infrastructure/)
MOD_INFRA="$TMP_WT/backend/app/ingestao/infrastructure/_sonda_mordida.py"
MOD_DOM="$TMP_WT/backend/app/ingestao/domain/_sonda_mordida.py"
printf 'VALOR = 1\n' > "$MOD_INFRA"
printf 'from app.ingestao.infrastructure._sonda_mordida import VALOR\n' > "$MOD_DOM"

if LINT_IMP_OUT="$(cd "$TMP_WT/backend" && uv run lint-imports 2>&1)"; then
  reprovar CA8-EX2a "lint-imports saiu com 0 após injetar import de infrastructure em domain"
elif ! grep -qE 'Camadas dos contextos hexagonais.*BROKEN' <<<"$LINT_IMP_OUT" \
  || ! grep -qF 'app.ingestao.domain._sonda_mordida' <<<"$LINT_IMP_OUT"; then
  reprovar CA8-EX2a "lint-imports não nomeou o contrato e o módulo: $LINT_IMP_OUT"
else
  pass CA8-EX2a "mordida do import-linter falhou nomeando o contrato e o módulo"
fi
rm -f "$MOD_INFRA" "$MOD_DOM"

# CA8-EX2b: mordida do gitleaks (chave falsa estilo AWS aleatória montada em runtime)
CORPO_AWS="$(printf '%s\n' {A..Z} {2..7} | shuf -n 16 | tr -d '\n')"
FAKE_FILE="$TMP_WT/sonda_gitleaks_mordida.txt"
printf 'aws_access_key_id = "%s%s"\n' AKIA "$CORPO_AWS" > "$FAKE_FILE"
git -C "$TMP_WT" add "$(basename "$FAKE_FILE")"

if GITL_OUT="$(make -C "$TMP_WT" gate-gitleaks 2>&1)"; then
  reprovar CA8-EX2b "gate-gitleaks saiu com 0 com chave falsa no formato AWS"
elif ! grep -qE '^File: +sonda_gitleaks_mordida\.txt' <<<"$GITL_OUT" \
  || ! grep -A1 -E '^File: +sonda_gitleaks_mordida\.txt' <<<"$GITL_OUT" | grep -qE '^Line: +1$'; then
  reprovar CA8-EX2b "gitleaks não citou sonda_gitleaks_mordida.txt com a linha"
elif grep -qF "$CORPO_AWS" <<<"$GITL_OUT"; then
  reprovar CA8-EX2b "gitleaks imprimiu o segredo (sem --redact)"
else
  pass CA8-EX2b "mordida do gitleaks apontou arquivo e linha, com o valor redigido"
fi
git -C "$TMP_WT" reset -q HEAD "$(basename "$FAKE_FILE")"
rm -f "$FAKE_FILE"

# CA8-EX2c: mordida da cobertura de ramos (injeta ramos não cobertos em ingestao)
COV_FILE="$TMP_WT/backend/app/ingestao/domain/_sonda_cov_mordida.py"
cat <<'EOF' > "$COV_FILE"
def ramos_nao_cobertos(flag: bool) -> int:
    if flag:
        return 1
    return 2
EOF
if COV_OUT="$(make -C "$TMP_WT" gate-cobertura 2>&1)"; then
  reprovar CA8-EX2c "gate-cobertura saiu com 0 com pacote ingestao abaixo do piso"
elif ! grep -qE 'ingestao.*ABAIXO DO PISO' <<<"$COV_OUT"; then
  reprovar CA8-EX2c "gate-cobertura não nomeou 'ingestao' abaixo do piso: $(tail -n 15 <<<"$COV_OUT")"
else
  pass CA8-EX2c "mordida de cobertura derrubou o gate: $(grep -m1 -E 'ingestao.*ABAIXO DO PISO' <<<"$COV_OUT")"
fi
rm -f "$COV_FILE"

# CA8-ADV1: gate do meio falha (vulture) mas os seguintes rodam e saída final != 0
DEAD_FILE="$TMP_WT/backend/app/ingestao/domain/_sonda_vulture_morta.py"
cat <<'EOF' > "$DEAD_FILE"
def funcao_morta_para_teste_vulture() -> int:
    return 42
EOF
ADV1_LOG="$TMP_OUT/gates_adv1.log"
ADV1_RC=0
"${LIMITE_MEMORIA[@]}" \
  make -C "$TMP_WT" gates >"$ADV1_LOG" 2>&1 || ADV1_RC=$?
ADV1_OK=1
(( ADV1_RC != 0 )) || { ADV1_OK=0; reprovar CA8-ADV1 "make gates saiu com 0 com função morta"; }
grep -qE '^\[gate\] vulture: FALHOU$' "$ADV1_LOG" || { ADV1_OK=0; reprovar CA8-ADV1 "sem '[gate] vulture: FALHOU'"; }
grep -qF 'funcao_morta_para_teste_vulture' "$ADV1_LOG" || { ADV1_OK=0; reprovar CA8-ADV1 "vulture não nomeou a função"; }
grep -qE '^\[gate\] build: OK$' "$ADV1_LOG" || { ADV1_OK=0; reprovar CA8-ADV1 "o último gate (build) não rodou OK"; }
(( ADV1_OK )) && pass CA8-ADV1 "falha do vulture não interrompe os seguintes e a saída é $ADV1_RC"
rm -f "$DEAD_FILE"

# CA8-ADV2: ferramenta ausente (sem semgrep no PATH e sem Docker) sai != 0 dizendo o que falta (nunca skip)
for scanner in semgrep gitleaks trivy; do
  if ADV2_OUT="$(PATH="/usr/bin:/bin" DOCKER_HOST="unix:///nonexistent" make -C "$ROOT_DIR" "gate-$scanner" 2>&1)"; then
    reprovar CA8-ADV2 "gate-$scanner sem Docker saiu com 0"
  elif grep -qiE 'skip|pulad' <<<"$ADV2_OUT"; then
    reprovar CA8-ADV2 "gate-$scanner reportou skip: $ADV2_OUT"
  elif ! grep -qE 'falta o Docker' <<<"$ADV2_OUT" || ! grep -qF "[gate] $scanner: FALHOU" <<<"$ADV2_OUT"; then
    reprovar CA8-ADV2 "gate-$scanner não disse o que falta: $ADV2_OUT"
  else
    pass CA8-ADV2 "gate-$scanner sem Docker falha dizendo o que falta"
  fi
done

# CA8-ADV3: remove worktree e garante git status --porcelain igual ao inicial
remover_copia
STATUS_AFTER="$(git -C "$ROOT_DIR" status --porcelain)"
if git -C "$ROOT_DIR" worktree list --porcelain | grep -qF "$TMP_WT"; then
  reprovar CA8-ADV3 "a cópia continua registrada em git worktree list"
elif [[ -n "$STATUS_AFTER" || "$STATUS_BEFORE" != "$STATUS_AFTER" ]]; then
  reprovar CA8-ADV3 "git status mudou: $(diff <(echo "$STATUS_BEFORE") <(echo "$STATUS_AFTER"))"
else
  pass CA8-ADV3 "cópia removida e árvore igual à de antes"
fi

echo "[CA-8] reprovações: $REPROVADOS"
(( REPROVADOS == 0 ))
