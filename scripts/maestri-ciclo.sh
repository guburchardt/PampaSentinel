#!/usr/bin/env bash
# Pre-run da rotina "Ciclo" do Maestri (modo autônomo, AGENTS.md). Uso: maestri-ciclo.sh <raiz do repo>
# A saída vira o comando que a rotina manda ao Maestro ({{output}}). Sair com 1 pula o disparo, sem gastar token.
# Estado em <raiz>/.maestri/ciclo, uma linha: "<estado> <resto>".
#   fechada N  -> há rodada pendente no roadmap: manda /clear e passa a "limpa N"
#   limpa N    -> manda o pedido de abertura; quem passa a "aberta" é o Maestro, ao começar
#   aberta N, parada <motivo>, sem arquivo -> não dispara
R="${1:?uso: maestri-ciclo.sh <raiz do repo>}"
E="$R/.maestri/ciclo"
ROADMAP="$R/docs/roadmap.md"
[ -f "$E" ] && [ -f "$ROADMAP" ] || exit 1
read -r estado resto < "$E" || true
pendente() { grep -m1 -E '^## \[ \] Rodada ' "$ROADMAP" | sed -E 's/^## \[ \] //'; }
case "$estado" in
  fechada)
    [ -n "$(pendente)" ] || exit 1
    printf 'limpa %s\n' "$resto" > "$E"
    printf '/clear'
    ;;
  limpa)
    prox="$(pendente)"
    [ -n "$prox" ] || exit 1
    printf 'Modo autônomo (AGENTS.md, seção "Modo autônomo"): abra a próxima rodada pendente de docs/roadmap.md, que é "%s". Antes de tudo, grave "aberta" e o número dela em .maestri/ciclo.' "$prox"
    ;;
  *) exit 1 ;;
esac
