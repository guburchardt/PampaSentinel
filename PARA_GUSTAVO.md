# PARA_GUSTAVO

Ações que só o Gustavo pode fazer. Fonte única; o second brain só aponta para cá.

## Abertos
- [ ] Montar o canvas no app do Maestri pelo `~/.claude/skills/kit-maestri/GUIA-CANVAS.md`, seção "Projeto novo (com a
      Partitura)", e dizer ao Maestro, uma vez: "inicie o modo autônomo pelo AGENTS.md". Daí em diante as rodadas de
      `docs/roadmap.md` rodam sozinhas. Não trave a nota SPEC.
- [ ] Chave do Claude no `.env` (`LLM_API_KEY`): a de 2026-12-08 vale 7 dias. Se a rodada 3 (chat) ou a 4 (RAG)
      ainda não tiver fechado quando ela vencer, ponha uma nova. Com a chave vencida, a rodada fecha com ressalva,
      provada só com o adaptador falso do LLM.
- [ ] Antes da rodada 3 (chat): pôr a chave do LangSmith Cloud no `.env`. Sem ela, a rodada 3 fecha com ressalva, sem
      trace nem dataset de avaliação no LangSmith.
- [ ] Rever as decisões que o Maestro tomar no seu lugar (Gate 1 e PERGUNTAS DE PRODUTO de cada rodada, arquivadas em
      `docs/specs/`). O que você mudar vira rodada nova.

## Feitos
- [x] 2026-12-08: provedor do LLM hospedado escolhido (Claude, API da Anthropic) e chave posta no `.env`. Haiku nos
      testes rápidos, Sonnet nos testes finais.
