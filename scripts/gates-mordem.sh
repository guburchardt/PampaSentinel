#!/usr/bin/env bash
# Prova que os gates mordem (CA-8, D20): numa cópia do HEAD, injeta um defeito por vez e exige que o gate falhe
# apontando o defeito. Pede a infra do compose no ar e o .env da raiz. Não escreve na árvore de trabalho.
set -euo pipefail

raiz="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
estado_antes="$(git -C "$raiz" status --porcelain)"
temporaria="$(mktemp -d)"
copia="$temporaria/copia"
erros=0
mordidas=0

limpar() {
  if [[ -d "$copia" ]]; then git -C "$raiz" worktree remove --force "$copia"; fi
  rm -rf "$temporaria"
}
trap limpar EXIT

preparar() {
  git -C "$raiz" worktree add --quiet --detach "$copia" HEAD
  ln -s "$raiz/.env" "$copia/.env"
  # Dependências próprias da cópia: um link para as da árvore deixaria o gate alterá-las.
  (cd "$copia/backend" && uv sync --locked --quiet)
  (cd "$copia/frontend" && pnpm install --frozen-lockfile --prefer-offline --reporter=silent)
}

# morder <gate> <trecho que a saída precisa ter>: o defeito já está na cópia.
morder() {
  local gate="$1" esperado="$2" saida codigo=0
  mordidas=$((mordidas + 1))
  saida="$(make --no-print-directory -C "$copia" "gate-$gate" 2>&1)" || codigo=$?
  if ((codigo != 0)) && grep -qF "[gate] $gate: FALHOU" <<<"$saida" && grep -qE "$esperado" <<<"$saida"; then
    echo "[mordida] $gate: OK (saída $codigo)"
    grep -m3 -E "$esperado" <<<"$saida" | sed 's/^/    /'
  else
    echo "[mordida] $gate: NÃO MORDEU (saída $codigo, esperava /$esperado/)"
    tail -n 30 <<<"$saida" | sed 's/^/    /'
    erros=$((erros + 1))
  fi
  git -C "$copia" clean -qfd -- backend/app sonda_mordida.txt frontend/src sonda_trivy
}

mordida_import_linter() {
  local ingestao="$copia/backend/app/ingestao"
  echo 'VALOR = 1' >"$ingestao/infrastructure/sonda_mordida.py"
  echo 'from app.ingestao.infrastructure.sonda_mordida import VALOR' >"$ingestao/domain/sonda_mordida.py"
  morder import-linter 'app\.ingestao\.domain\.sonda_mordida'
}

mordida_gitleaks() {
  # Chave falsa no formato da AWS, montada agora: 16 caracteres distintos, nunca a chave de exemplo da AWS,
  # que o gitleaks ignora de propósito.
  local corpo
  corpo="$(printf '%s\n' {A..Z} {2..7} | shuf -n 16 | tr -d '\n')"
  printf 'aws_access_key_id = "%s%s"\n' AKIA "$corpo" >"$copia/sonda_mordida.txt"
  morder gitleaks '^File: +sonda_mordida\.txt'
}

mordida_cobertura() {
  printf '%s\n' 'def ramos_sem_teste(flag: bool) -> int:' '    if flag:' '        return 1' '    return 2' \
    >"$copia/backend/app/ingestao/domain/sonda_mordida.py"
  morder cobertura 'ingestao: .*ABAIXO DO PISO'
}

mordida_semgrep() {
  printf '%s\n' 'import subprocess' '' '' 'def roda(cmd: str) -> None:' '    subprocess.call(cmd, shell=True)' \
    >"$copia/backend/app/ingestao/infrastructure/sonda_mordida.py"
  morder semgrep 'subprocess-shell-true'
}

mordida_trivy() {
  # Dependência com CVE HIGH/CRITICAL corrigida (passa pelo --ignore-unfixed).
  mkdir -p "$copia/sonda_trivy"
  printf 'django==2.2.0\n' >"$copia/sonda_trivy/requirements.txt"
  morder trivy 'sonda_trivy/requirements\.txt'
}

mordida_front() {
  # Defeito só no front: prova que o gate roda o segundo comando e não engole a falha dele.
  printf 'export const sondaMordida = (x: any) => x\n' >"$copia/frontend/src/sondaMordida.ts"
  morder lint 'sondaMordida\.ts'
}

preparar
mordida_import_linter
mordida_gitleaks
mordida_cobertura
mordida_semgrep
mordida_trivy
mordida_front

limpar
if [[ "$(git -C "$raiz" status --porcelain)" != "$estado_antes" ]]; then
  echo "[mordida] git status mudou durante a prova (outro agente na mesma pasta também muda)"
  erros=$((erros + 1))
fi
((erros == 0)) || exit 1
echo "[mordida] $mordidas de $mordidas mordidas; cópia removida e árvore igual"
