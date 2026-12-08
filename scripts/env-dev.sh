#!/usr/bin/env bash
# Acrescenta ao .env da raiz as variáveis do .env.example que faltam; senha (*_SENHA) ausente ou vazia ganha valor
# aleatório. Não imprime valor e não altera linha existente: acrescenta no fim, e a última ocorrência vale.
set -euo pipefail

raiz="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
destino="$raiz/.env"
umask 077
touch "$destino"
# O umask só vale para arquivo novo; um .env copiado do exemplo chega com 664.
chmod 600 "$destino"
# Sem quebra de linha no fim, o acréscimo emendaria na última linha.
[[ -z "$(tail -c1 "$destino")" ]] || echo >>"$destino"

while IFS= read -r linha; do
  [[ "$linha" =~ ^([A-Z][A-Z0-9_]*)=(.*)$ ]] || continue
  nome="${BASH_REMATCH[1]}"
  valor="${BASH_REMATCH[2]}"
  atual="$(grep "^$nome=" "$destino" | tail -n1 || true)"
  if [[ "$nome" == *_SENHA ]]; then
    [[ -z "${atual#"$nome="}" ]] || continue
    valor="$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')"
  else
    [[ -z "$atual" ]] || continue
  fi
  printf '%s=%s\n' "$nome" "$valor" >>"$destino"
  echo "acrescentada: $nome"
done <"$raiz/.env.example"
