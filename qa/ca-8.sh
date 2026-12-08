#!/usr/bin/env bash
# Aceitação CA-8 — Gates locais limpos e que mordem

source "$(dirname "$0")/_lib.sh"

TMP_WT=""
TMP_OUT="$(mktemp -d)"

cleanup() {
  if [[ -n "$TMP_WT" ]] && [[ -d "$TMP_WT" ]]; then
    git -C "$ROOT_DIR" worktree remove --force "$TMP_WT" >/dev/null 2>&1 || rm -rf "$TMP_WT"
  fi
  if [[ -f "$COMPOSE_FILE" ]]; then
    dc_env up -d --wait --wait-timeout 180 >/dev/null 2>&1 || true
  fi
  rm -rf "$TMP_OUT"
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
load_env CA8-EX1

STATUS_BEFORE="$(git -C "$ROOT_DIR" status --porcelain)"

# Garante infra no ar para os testes de integração dos gates
dc_env up -d --wait --wait-timeout 180 >/dev/null || fail CA8-EX1 "infra não subiu"

# CA8-EX1: make gates no repo limpo sai com 0 e lista os 15 gates com OK
GATES_LOG="$TMP_OUT/gates.log"
if ! systemd-run --user --scope -q -p MemoryMax=8G -p MemorySwapMax=0 \
  make -C "$ROOT_DIR" gates >"$GATES_LOG" 2>&1; then
  tail -n 40 "$GATES_LOG" >&2 || true
  fail CA8-EX1 "make gates falhou no branch atual"
fi

EXPECTED_GATES=(
  lint format typecheck testes cobertura import-linter vulture deptry
  knip pip-audit pnpm-audit semgrep gitleaks trivy build
)
for g in "${EXPECTED_GATES[@]}"; do
  if ! grep -qE "^\[gate\] ${g}: OK$" "$GATES_LOG"; then
    fail CA8-EX1 "saída de make gates não trouxe '[gate] ${g}: OK'"
  fi
done

# Confere piso > 0 para todos os 7 pacotes no pyproject.toml
python3 -c '
import tomllib, sys
cfg = tomllib.load(open(sys.argv[1], "rb"))
cob = cfg.get("tool", {}).get("pampasentinel", {}).get("cobertura", {})
esperados = ["identidade", "plataforma", "ingestao", "dados", "alertas", "conhecimento", "assistente"]
for p in esperados:
    v = cob.get(p)
    assert isinstance(v, (int, float)) and v > 0, f"piso ausente ou <=0 para {p}: {v}"
' "$ROOT_DIR/backend/pyproject.toml" || fail CA8-EX1 "pisos de cobertura de ramos ausentes ou <= 0 em backend/pyproject.toml"
pass CA8-EX1 "todos os 15 gates OK e pisos de cobertura configurados"

# Cria worktree isolada para os testes de mordida (sem tocar na árvore principal)
TMP_WT="$(mktemp -d)"
rm -rf "$TMP_WT"
git -C "$ROOT_DIR" worktree add --detach "$TMP_WT" HEAD >/dev/null 2>&1 \
  || fail CA8-EX2 "falha ao criar git worktree temporária"

cp "$ENV_FILE" "$TMP_WT/.env"
[[ -d "$ROOT_DIR/backend/.venv" ]] && ln -s "$ROOT_DIR/backend/.venv" "$TMP_WT/backend/.venv"
[[ -d "$ROOT_DIR/frontend/node_modules" ]] && ln -s "$ROOT_DIR/frontend/node_modules" "$TMP_WT/frontend/node_modules"

# CA8-EX2a: mordida do import-linter (domain/ importando infrastructure/)
MOD_INFRA="$TMP_WT/backend/app/ingestao/infrastructure/_sonda_mordida.py"
MOD_DOM="$TMP_WT/backend/app/ingestao/domain/_sonda_mordida.py"
printf 'VALOR = 1\n' > "$MOD_INFRA"
printf 'from app.ingestao.infrastructure._sonda_mordida import VALOR\n' > "$MOD_DOM"

LINT_IMP_OUT="$(cd "$TMP_WT/backend" && uv run lint-imports 2>&1)" && {
  fail CA8-EX2 "lint-imports saiu com 0 após injetar import de infrastructure em domain"
}
if ! printf '%s' "$LINT_IMP_OUT" | grep -qiE 'ingestao|domain|infrastructure'; then
  fail CA8-EX2 "saída do lint-imports não nomeou o contrato/módulo violado: $LINT_IMP_OUT"
fi
rm -f "$MOD_INFRA" "$MOD_DOM"
pass CA8-EX2 "mordida do import-linter falhou nomeando a violação"

# CA8-EX2b: mordida do gitleaks (chave falsa estilo AWS aleatória montada em runtime)
CORPO_AWS="$(printf '%s\n' {A..Z} {2..7} | shuf -n 16 | tr -d '\n')"
FAKE_FILE="$TMP_WT/sonda_gitleaks_mordida.txt"
printf 'aws_access_key_id = "%s%s"\n' AKIA "$CORPO_AWS" > "$FAKE_FILE"
git -C "$TMP_WT" add "$(basename "$FAKE_FILE")"

GITL_OUT="$(make -C "$TMP_WT" gate-gitleaks 2>&1)" && {
  fail CA8-EX2 "gate-gitleaks saiu com 0 com chave falsa no formato AWS"
}
if ! printf '%s' "$GITL_OUT" | grep -q 'sonda_gitleaks_mordida.txt'; then
  fail CA8-EX2 "gitleaks não citou arquivo sonda_gitleaks_mordida.txt na saída"
fi
git -C "$TMP_WT" reset -q HEAD "$(basename "$FAKE_FILE")"
rm -f "$FAKE_FILE"
pass CA8-EX2 "mordida do gitleaks detectou segredo falso em cópia"

# CA8-EX2c: mordida da cobertura de ramos (injeta ramos não cobertos em ingestao)
COV_FILE="$TMP_WT/backend/app/ingestao/domain/_sonda_cov_mordida.py"
cat <<'EOF' > "$COV_FILE"
def ramos_nao_cobertos(flag: bool) -> int:
    if flag:
        return 1
    return 2
EOF
COV_OUT="$(make -C "$TMP_WT" gate-cobertura 2>&1)" && {
  fail CA8-EX2 "gate-cobertura saiu com 0 com pacote ingestao abaixo do piso"
}
if ! printf '%s' "$COV_OUT" | grep -q 'ingestao'; then
  fail CA8-EX2 "gate-cobertura não nomeou pacote 'ingestao': $COV_OUT"
fi
rm -f "$COV_FILE"
pass CA8-EX2 "mordida de cobertura derrubou gate nomeando o pacote"

# CA8-ADV1: gate do meio falha (vulture) mas os seguintes rodam e saída final != 0
DEAD_FILE="$TMP_WT/backend/app/ingestao/domain/_sonda_vulture_morta.py"
cat <<'EOF' > "$DEAD_FILE"
def funcao_morta_para_teste_vulture() -> int:
    return 42
EOF
ADV1_LOG="$TMP_OUT/gates_adv1.log"
if systemd-run --user --scope -q -p MemoryMax=8G -p MemorySwapMax=0 \
  make -C "$TMP_WT" gates >"$ADV1_LOG" 2>&1; then
  fail CA8-ADV1 "make gates saiu com 0 mesmo com função morta no vulture"
fi
grep -qE '^\[gate\] vulture: FALHOU$' "$ADV1_LOG" || fail CA8-ADV1 "saída não trouxe '[gate] vulture: FALHOU'"
grep -qE '^\[gate\] build: OK$' "$ADV1_LOG" || fail CA8-ADV1 "gates seguintes ao vulture (ex.: build) não rodaram"
rm -f "$DEAD_FILE"
pass CA8-ADV1 "falha em gate intermediário não interrompe os seguintes e sai != 0"

# CA8-ADV2: ferramenta ausente (sem semgrep no PATH e sem Docker) sai != 0 (nunca skip)
ADV2_OUT="$(PATH="/usr/bin:/bin" DOCKER_HOST="unix:///nonexistent" make -C "$ROOT_DIR" gate-semgrep 2>&1)" && {
  fail CA8-ADV2 "gate-semgrep sem Docker e sem semgrep saiu com 0"
}
if printf '%s' "$ADV2_OUT" | grep -qi 'skip'; then
  fail CA8-ADV2 "gate-semgrep reportou skip em vez de falhar: $ADV2_OUT"
fi
pass CA8-ADV2 "ferramenta ausente falha explicitamente sem skip"

# CA8-ADV3: remove worktree e garante git status --porcelain igual ao inicial
git -C "$ROOT_DIR" worktree remove --force "$TMP_WT" >/dev/null 2>&1 || rm -rf "$TMP_WT"
TMP_WT=""
STATUS_AFTER="$(git -C "$ROOT_DIR" status --porcelain)"
[[ "$STATUS_BEFORE" == "$STATUS_AFTER" ]] || fail CA8-ADV3 "git status mudou após testes de mordida"
pass CA8-ADV3 "worktree removida e working tree principal intocado"
