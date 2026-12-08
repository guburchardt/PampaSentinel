#!/usr/bin/env bash
# Uso: scanner.sh gitleaks|semgrep|trivy|semgrep-atualizar. Roda o scanner pela imagem fixada.
# O container recebe só uma foto dos arquivos que o git não ignora (rastreados e novos): o .env real nunca entra.
set -euo pipefail

GITLEAKS=zricethezav/gitleaks:v8.30.1@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f
SEMGREP=semgrep/semgrep:1.188.0@sha256:6b9720fe4840fd9469f9189ce61a8cfa5ff6200c786e7ef5a822c3ec58f880c8
TRIVY=aquasec/trivy:0.77.0@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36
# Tag própria: reconstruir a tag do compose faria o próximo "up" recriar o Postgres.
IMAGEM_POSTGRES=pampasentinel/postgres:gate

raiz="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
scanner="${1:?uso: scanner.sh gitleaks|semgrep|trivy|semgrep-atualizar}"

docker info >/dev/null 2>&1 || {
  echo "falta o Docker (daemon inacessível): o gate $scanner roda por imagem" >&2
  exit 1
}

trabalho="$(mktemp -d)"
trap 'rm -rf "$trabalho"' EXIT
foto="$trabalho/foto"
mkdir "$foto"
git -C "$raiz" ls-files -z --cached --others --exclude-standard |
  (cd "$raiz" && while IFS= read -r -d '' arquivo; do
    # Arquivo rastreado e apagado da árvore ainda aparece na lista.
    if [[ -e "$arquivo" || -L "$arquivo" ]]; then printf '%s\0' "$arquivo"; fi
  done) |
  tar -C "$raiz" --null --no-recursion -T - -cf - | tar -C "$foto" -xf -

rodar() {
  docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$foto:/src:ro" -w /src "$@"
}

gitleaks_() {
  local historico falhou=0
  historico="$(git -C "$raiz" rev-parse --path-format=absolute --git-common-dir)"
  local opcoes=(--config /src/.gitleaks.toml --redact --verbose --no-banner)
  rodar -v "$historico:/historico.git:ro" "$GITLEAKS" git /historico.git "${opcoes[@]}" || falhou=1
  rodar "$GITLEAKS" dir . "${opcoes[@]}" || falhou=1
  return "$falhou"
}

semgrep_() {
  # Regras do arquivo versionado e sem rede: o veredito só muda quando o repo muda (D26).
  rodar --network none "$SEMGREP" semgrep scan --metrics=off --disable-version-check --error \
    --config semgrep-regras.yml .
}

semgrep_atualizar() {
  rodar "$SEMGREP" python3 scripts/semgrep-regras.py >"$trabalho/regras.yml"
  cp "$trabalho/regras.yml" "$raiz/semgrep-regras.yml"
}

trivy_() {
  local cache="${XDG_CACHE_HOME:-$HOME/.cache}/pampasentinel-trivy" falhou=0
  local opcoes=(--cache-dir /cache --severity "HIGH,CRITICAL" --ignore-unfixed --exit-code 1
    --ignorefile /src/.trivyignore.yaml)
  mkdir -p "$cache"
  rodar -v "$cache:/cache" "$TRIVY" fs --scanners vuln,misconfig "${opcoes[@]}" . || falhou=1
  # A imagem vai como arquivo: montar o socket do Docker daria ao scanner o controle da máquina.
  docker build -q -t "$IMAGEM_POSTGRES" "$raiz/infra/postgres" >/dev/null
  docker save -o "$trabalho/postgres.tar" "$IMAGEM_POSTGRES"
  rodar -v "$cache:/cache" -v "$trabalho/postgres.tar:/postgres.tar:ro" "$TRIVY" image \
    --input /postgres.tar --scanners vuln "${opcoes[@]}" || falhou=1
  return "$falhou"
}

case "$scanner" in
  gitleaks) gitleaks_ ;;
  semgrep) semgrep_ ;;
  semgrep-atualizar) semgrep_atualizar ;;
  trivy) trivy_ ;;
  *)
    echo "scanner desconhecido: $scanner" >&2
    exit 2
    ;;
esac
