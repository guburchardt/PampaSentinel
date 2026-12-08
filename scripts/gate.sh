#!/usr/bin/env bash
# Uso: gate.sh <nome> <comando>... Roda todos os comandos, mesmo que um falhe, e imprime o veredito do gate.
set -uo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1
(($# > 1)) || { echo "uso: gate.sh <nome> <comando>..." >&2; exit 2; }
nome="$1"
shift

falhou=0
for comando in "$@"; do
  printf '[gate] %s> %s\n' "$nome" "$comando"
  bash -eo pipefail -c "$comando" 2>&1 || falhou=1
done

if ((falhou)); then
  echo "[gate] $nome: FALHOU"
  exit 1
fi
echo "[gate] $nome: OK"
