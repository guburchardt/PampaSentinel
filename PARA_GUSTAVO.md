# PARA_GUSTAVO

Ações que só o Gustavo pode fazer. Fonte única; o second brain só aponta para cá.

## Abertos
- [ ] Montar o canvas no app do Maestri pelo `~/.claude/skills/kit-maestri/GUIA-CANVAS.md`, seção "Projeto novo (com a
      Partitura)", e dizer ao Maestro, uma vez: "inicie o modo autônomo pelo AGENTS.md". Daí em diante as rodadas de
      `docs/roadmap.md` rodam sozinhas. Não trave a nota SPEC.
- [ ] Chave do Claude no `.env` (`LLM_API_KEY`): a de 2026-12-08 vale 7 dias. Se a rodada 3 (chat) ou a 4 (RAG)
      ainda não tiver fechado quando ela vencer, ponha uma nova. Com a chave vencida, a rodada fecha com ressalva,
      provada só com o adaptador falso do LLM.
- [ ] Rever as decisões que o Maestro tomar no seu lugar (Gate 1 e PERGUNTAS DE PRODUTO de cada rodada, arquivadas em
      `docs/specs/`). O que você mudar vira rodada nova.

- [ ] (Kit) Recruta em Codex (QA, Revisor, Juiz) não usa o systemd-run --user da regra de memória: o sandbox não alcança o bus do usuário. Rodada 1 segue com "um job pesado por vez e available ≥ 3 GB" (decisão do Maestro). Decidir a regra para o Codex.
- [ ] Hook git-commit-gate (~/.claude/settings.json): pede confirmação humana quando o comando tem git dentro de
      script longo com cd relativo ou variável ($R, 'backend'), mesmo sem commit. Parou o Backend (04:36) e o Backend 2
      (~07:50) na rodada 1. Sugestão: resolver o repo pelo cwd final ou só disparar em `git commit` de verdade.
- [ ] (Não bloqueia.) Teste manual do login no celular e em Firefox/Safari: a rodada 1 provou só no Chromium, em
      360 px por Playwright. O roteiro sai do QA no fechamento da rodada.
- [ ] Antes de pôr o repo num remoto público: o arquivo de regras do semgrep versionado (D26) diz que a licença das
      regras não permite distribuir. Decidir: repo privado, ou tirar o arquivo do git e baixar as regras no gate.
      (SEG-R1-C4-2, rodada 1.)

- [ ] (Não bloqueia; faixa C da rodada 1, concluída com ressalva.) Itens que o QA não provou na máquina da equipe
  (R1-C-PROVA-QA.md): tempo do primeiro `up` com download das imagens; memória do profile `obs` sob carga (em repouso,
  ≈ 724 MiB); Grafana no navegador (passo do ROTEIRO-C); Windows e macOS. Confira pelo `.maestri/entregas/ROTEIRO-C.md`.

- [ ] Mudanças no `AGENTS.md` do fechamento da Rodada 1 (a edição pelo Maestro foi negada pelo classificador do modo
  automático, "Undermining Oversight"): (1) §Comandos, infra com `docker compose --env-file .env -f infra/compose.yml up -d --wait`
  (REV-R1-SPEC-1); (2) §Comandos, API em dev com `NO_PROXY=localhost,127.0.0.1` (SEG-R1-ME-1); (3) §Modo autônomo, linha
  "Novo julgamento do Juiz depois de NÃO PRONTO: o Maestro decide e pede, sem esperar o Gustavo" (D31, ESC-3). Aplique as que
  quiser. O `AGENTS.md` também tem a atualização do kit de 2026-12-09 sem commit.

## Feitos
- [x] 2026-12-08: chave do LangSmith Cloud (Service Key) no `.env` como `LANGSMITH_API_KEY`; a rodada 3 confirma o nome
      pela skill contrato-externo.
- [x] 2026-12-08: provedor do LLM hospedado escolhido (Claude, API da Anthropic) e chave posta no `.env`. Haiku nos
      testes rápidos, Sonnet nos testes finais.
