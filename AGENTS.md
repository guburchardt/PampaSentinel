# PampaSentinel

Protótipo de inteligência de risco de desastres para a defesa civil do RS: integra dados meteorológicos, hidrológicos,
demográficos e de ocorrências em um painel de consulta, um painel de alertas e um chat com interface gerada pelo OpenUI.

## Stack
- Arquitetura: monólito modular, hexagonal por contexto, orientado a eventos. Três processos da mesma base: API, worker
  e scheduler.
- Front: Vite, React 19, TypeScript, OpenUI (`@openuidev/react-ui`, `@openuidev/react-lang`), MapLibre no mapa, `pnpm`.
- Back: Python 3.12, FastAPI, LangGraph, `uv`.
- Dados: Postgres com PostGIS e pgvector, um schema por contexto, Row-Level Security. Redis só para cache e contadores
  de throttling.
- Mensageria: RabbitMQ (eventos entre contextos, outbox transacional, DLQ).
- Autenticação: Keycloak (OIDC, Authorization Code + PKCE). A API valida o JWT; a autorização fica na API e no RLS.
- RAG: busca híbrida (`tsvector` em português + pgvector, fusão por RRF) com embedding local (modelo definido no spike).
  GraphRAG fica fora até o dataset de avaliação pedir.
- LLM no protótipo: hospedado, Claude (API da Anthropic), configurado por env (nomes em `.env.example`). Use
  `claude-haiku-5-5` nos testes rápidos e `claude-sonnet-5-5` nos testes finais. A forma do adaptador (SDK da Anthropic
  ou endpoint compatível com OpenAI) sai do spike da rodada 3.
- Observabilidade: OpenTelemetry, Prometheus, Loki, Tempo e Grafana (profile `obs` do compose). Trace do agente no
  LangSmith Cloud, só no protótipo.
- Visual: `DESIGN.md` na raiz (a criar), a partir do da IBM no awesome-design-md, com as cores gaúchas.

## Comandos
Comandos-alvo: valem a partir do scaffold (o código ainda não existe). O scaffold segue estes nomes.
- Instalar: `cd backend && uv sync` | `cd frontend && pnpm install`
- Infra de dev: `docker compose -f infra/compose.yml up -d` (observabilidade: mais `--profile obs`). Portas: Postgres 5442,
  Redis 6390, RabbitMQ 5682 e 15682, Keycloak 8190 (fora das que outros projetos da máquina usam)
- API em dev: `cd backend && uv run uvicorn app.main:app --reload --port 8040`
- Worker e scheduler em dev: `cd backend && uv run python -m app.worker` | `uv run python -m app.scheduler`
- Front em dev: `cd frontend && pnpm dev` (porta 5173)
- Testes (todos / um arquivo): `cd backend && uv run pytest` / `uv run pytest tests/<arquivo>.py` |
  `cd frontend && pnpm test` / `pnpm test <arquivo>`
- Lint e formatação: `cd backend && uv run ruff check . && uv run ruff format --check .` | `cd frontend && pnpm lint`
- Type-check: `cd backend && uv run mypy app` | `cd frontend && pnpm typecheck`
- Build: `cd frontend && pnpm build`

## Estrutura
```
backend/
  app/
    ingestao/      domain/ application/ infrastructure/ api/   (hexagonal completo)
    alertas/       domain/ application/ infrastructure/ api/   (hexagonal completo)
    assistente/    domain/ application/ infrastructure/ api/   (hexagonal completo: agente LangGraph e tools)
    dados/         consultas/ api/                             (enxuto: leitura com filtro, SQL direto)
    conhecimento/  (RAG; forma definida na SPEC da rodada)
    identidade/    (validação do JWT do Keycloak e papéis)
    main.py        composition root da API
    worker.py      consumidores do RabbitMQ
    scheduler.py   disparo dos conectores
  tests/
frontend/
  src/  pages/ components/ openui/
mocks/             serviços falsos das fontes sem API pública (CEMADEN, S2iD, ANA)
infra/             compose.yml, realm do Keycloak, configuração da observabilidade
scripts/           maestri-ciclo.sh (pre-run da rotina "Ciclo" do modo autônomo)
docs/
  specs/           SPEC ativa, modelos e rodadas arquivadas
  contratos.md     contratos de API e de eventos
```

## Convenções
- Regra de dependência: `domain/` não importa nada de fora; `application/` só importa `domain/`; adaptadores ficam em
  `infrastructure/`. Um contexto só fala com outro por evento ou pela fachada pública dele. O `import-linter` verifica
  no CI.
- Porta (ABC) só onde existem duas implementações reais (fonte real e mock, LLM hospedado e local). Sem interface
  "para o futuro". Em `dados/`, a rota chama a função de consulta SQL direto.
- Funções com até 50 linhas; sem abstração antes do segundo uso.
- Commits pequenos, no padrão Conventional Commits.
- Segredo só em `.env`, fora do git. Chave e certificado de teste são gerados em memória pelo teste, nunca gravados
  no repo (arquivo `.pem` ou `.env.*` fora do `.gitignore` faz o gate de commit pedir confirmação humana e para a
  rodada).
- Conector de fonte externa só com contrato citado (skill `contrato-externo`). Toda fonte externa tem um mock em
  `mocks/` com o mesmo contrato, e a mesma suíte de contrato roda nos dois.
- Chamada a fonte externa: timeout, um cliente `httpx` por fonte, circuit breaker, retry com backoff e limite de taxa
  por fonte.
- Banco: cada contexto é dono do seu schema; a API abre a transação com `SET LOCAL` de usuário, organização e papel
  (RLS). O agente usa role somente leitura, sobre views, e tools tipadas (nada de SQL livre).
- Evento: gravado no outbox na mesma transação do dado; consumidor idempotente.
- Log: `structlog` em JSON no stdout, com `trace_id`; sem dado pessoal nem segredo.
- Gates do CI, além de lint, type-check e testes: `import-linter`; cobertura de ramos por pacote; `vulture`, `deptry` e
  `knip` (código morto e dependência sem uso); `pip-audit`, `pnpm audit`, `semgrep`, `gitleaks` e `trivy`.

## Definição de pronto
- Lint, type-check e testes limpos, com os comandos acima.
- Critérios de aceite da SPEC com evidência (comando e saída).
- Documentação afetada atualizada.
- Nenhum segredo em código, log ou commit.

## Modo autônomo (só neste projeto)
Decisão do Gustavo em 2026-12-08: as rodadas de `docs/roadmap.md` rodam em sequência, sem ação dele. Esta seção
prevalece sobre a role do Maestro e sobre o resto deste arquivo onde houver diferença.
- Gate 1: o Maestro aprova a SPEC depois de o Analista pôr os exemplos e de o Revisor conferir que cada critério de
  aceite é verificável por comando. Registre no QUADRO "Gate 1 aprovado pelo Maestro (modo autônomo)". A nota SPEC não
  é travada.
- Pergunta de produto: o Maestro escolhe a opção que recomendaria, registra o bloco em PERGUNTAS DE PRODUTO com
  "decidido pelo Maestro" e segue. O Gustavo revê depois; mudança dele vira rodada nova.
- Integração: o Maestro faz os Lands (`maestri floor land`) e, no fechamento, depois do Gate 3, o merge do branch da
  rodada em `main` (`git merge --no-ff`). O branch da rodada seguinte nasce de `main`.
- Ação que só humano faz (chave de API, conta em serviço, teste manual): linha em `PARA_GUSTAVO.md`, tarefa "concluída
  com ressalva", e a rodada segue com o adaptador falso ou o mock. Nunca espere por ela.
- Critério de conclusão de rodada: só itens que um agente verifica por comando.
- Parada: três ciclos de correção sem sucesso mais uma tentativa do Debugger, achado 🔴 de segurança sem correção, ou
  ação destrutiva fora do repo. Grave `parada <motivo>` em `.maestri/ciclo`, registre em `PARA_GUSTAVO.md`, avise com
  `maestri notify` e encerre o turno. Não abra a rodada seguinte.
- Ciclo entre rodadas, pela rotina "Ciclo" (`<raiz>` é o caminho absoluto do repo):
  1. Na primeira abertura, crie a rotina, uma vez:
     `maestri routine create "Ciclo" --every 3m --no-notify --pre-run "bash <raiz>/scripts/maestri-ciclo.sh <raiz>" --command "{{output}}"`
  2. Ao abrir uma rodada, grave o estado: `echo "aberta <N>" > <raiz>/.maestri/ciclo`.
  3. No fim do fechamento, depois de recomeçar as notas: troque `[ ]` por `[x]` no título da rodada em
     `docs/roadmap.md`, faça o commit e o merge em `main`, grave `echo "fechada <N>" > <raiz>/.maestri/ciclo` e encerre
     o turno. A rotina manda `/clear` ao Maestro e, no disparo seguinte, o pedido de abertura da próxima rodada.
  4. Sem rodada pendente no roadmap, a rotina não dispara mais: desligue-a (`maestri routine disable "Ciclo"`) e avise
     com `maestri notify`.

## Mapa de contexto
- Precedência: SPEC aprovada da rodada > produto (backlog ou documento de produto, se houver) > decisões D numeradas
  (`decisoes.md` do second brain) > código e testes > demais docs > resto do second brain.
- Nota SPEC do Maestri e `docs/specs/SPEC.md`: o mesmo conteúdo (a nota grava no arquivo), a SPEC ativa.
  `docs/specs/AAAA-MM-DD-<feature>*.md`: SPEC, DECISÕES, RELATÓRIOS e QUADRO de rodadas anteriores.
- Second brain (fora do repo), pasta do projeto: `README.md`, `decisoes.md` (registro oficial da série D: decisão,
  porquê e alternativas), `bugs.md` e `progresso.md`.

## Nunca faça
- Push em qualquer forma e force push (o repo não tem remoto; publicar é do Gustavo). Commit direto em `main`: só o
  merge do branch da rodada, feito pelo Maestro no fechamento. Recruta commita só no branch da rodada.
- Editar `docs/specs/SPEC.md` direto: a SPEC só muda pela nota.

## Memória e ações humanas
- Second brain: todos leem. Só escrevem o Maestro e as sessões do Gustavo fora do Maestri. Recruta põe decisões, bugs e
  aprendizados em DECISÕES E RISCOS da ENTREGA.
- Ação que só o Gustavo pode fazer (deploy, chave, loja, sign-off, cliente): vai para `PARA_GUSTAVO.md` na raiz, na
  parte de abertos (fonte única; o second brain só aponta para ele). A tarefa fecha como "concluída com ressalva".
- Decisão de produto (o que o usuário vê ou recebe): nota PERGUNTAS DE PRODUTO, uma por vez, com exemplo; o
  Maestro decide como diz a seção "Modo autônomo" e o item não espera.

## No Maestri
- Seu papel vem da sua role; este arquivo vale para todos os agentes.
- Terminais: preset nativo do Maestri, com modelo e esforço no próprio comando (lista em
  `~/.claude/skills/kit-maestri/PRESETS.md`). O Maestro recruta com
  `maestri recruit "<Nome>" --preset "<preset>" --role "<role>"` (tabela na role dele). Núcleo deste projeto: Backend, Frontend, QA, Revisor e Segurança.
  Portais, que o Maestro liga ao Frontend e ao QA: `http://localhost:5173` (app em dev).
- Juiz: sim (decisão do Gustavo em 2026-12-09, valendo já no Gate 3 da rodada 1). O Juiz roda no preset GPT Astra
  high; cada faixa leva a PROVA do QA e o julgamento do Juiz antes do Gate 3 (modelos em `docs/specs/MODELOS.md`).
- Notas: SPEC (neste projeto não é travada), DECISÕES e RELATÓRIOS (corrente dos recrutas); QUADRO, PARA_GUSTAVO
  (`PARA_GUSTAVO.md`) e PERGUNTAS DE PRODUTO, só do Maestro. Modelos em `docs/specs/MODELOS.md`. CLI: `maestri list`
  primeiro; `note read` por seção; `note edit`, nunca `note write` em nota com conteúdo.
- Arquivos da rodada, fora do git, em `.maestri/`: `cartoes/<ID>.md`, `entregas/<ID>-<Nome>.md` e `capturas/<ID>/`. Toda
  tarefa termina com a ENTREGA em arquivo (com NÃO VERIFICADO) e o aviso
  `maestri ask "Maestro" "ENTREGA <ID> <STATUS> <arquivo>"`.
- Faixas e floors: todos no Ground, no branch da rodada. Floor só quando duas faixas mexem no mesmo app (ou no mesmo
  repo, se ele tem um app só); os agentes ficam no Ground (notas e portais não cruzam floor) e trabalham na pasta do floor
  indicada no cartão. Dependência entre faixas só pelo branch da rodada, nunca merge de floor para floor. Floor que sobe
  servidor ou migra banco usa banco `pampasentinel_<floor>`, vhost próprio no RabbitMQ, prefixo próprio no Redis e as portas de dev (API 8040 e front 5173) somadas de 100 por floor.
- Git no Ground compartilhado: `git add <caminhos>`, nunca `-A`; com `index.lock`, esperar e repetir.
- Verificação: o QA prova por E2E ou script, com dados reais, no próprio ambiente; o Portal é para o Gustavo acompanhar
  e para Android. Servidor de dev em terminal Shell próprio.
- Decisões novas: registro oficial no `decisoes.md` do second brain (decisão, porquê e alternativas), continuando a
  série D. O contrato fica em `docs/contratos.md`. Nada de série ADR nem `docs/adr/`.
- Fechamento da rodada (Maestro), nesta ordem (os comandos estão na role do Maestro):
  1. Arquive as notas SPEC, DECISÕES, RELATÓRIOS, QUADRO e PERGUNTAS DE PRODUTO em
     `docs/specs/AAAA-MM-DD-<feature>.md`, `…-decisoes.md`, `…-relatorios.md`, `…-quadro.md` e `…-perguntas.md`.
  2. Consolide, a partir das DECISÕES E RISCOS das ENTREGAs, as decisões no `decisoes.md` do second brain e os bugs no
     `bugs.md`; o contrato vai para `docs/contratos.md`, com o número da decisão. A narrativa (`progresso.md`, `hot.md`,
     `memory.md`) é do documentador automático.
  3. Mova cartões, ENTREGAs e capturas para `.maestri/arquivo/AAAA-MM-DD-<feature>/` e recrie as pastas vazias.
  4. `maestri floor list` sem floor da rodada (Land feito pelo Maestro).
  5. `/clear` no núcleo e `maestri dismiss` nos recrutados sob demanda; o núcleo fica. Mudança de role, de settings ou
     do AGENTS.md: agora, não antes.
  6. As notas recomeçam de `docs/specs/MODELOS.md` (`note write`, com o conteúdo já arquivado). Depois, o passo 3 do
     ciclo da seção "Modo autônomo".
- Abertura da rodada (Maestro): confira que o fechamento anterior está completo; a SPEC nova parte do modelo, na nota,
  com os critérios e os exemplos escritos pelo Analista; o Gate 1 segue a seção "Modo autônomo".

## Autonomia
O Maestro decide sozinho, sem esperar o Gustavo:
- design, cartões de tarefa e recrutamento (o núcleo fica no canvas; os outros entram sob demanda pelo preset, com
  `maestri recruit`, e saem no fechamento; dispensar alguém do núcleo, só com pedido explícito do Gustavo);
- correções e ajustes de contrato que não mudam a SPEC aprovada, registrados como decisão D;
- branch, commit e merge de faixa no branch da rodada;
- Gate 1, perguntas de produto, Lands e o merge da rodada em `main`, como diz a seção "Modo autônomo".

Não espera o Gustavo para nada. O que antes era escalação (ação destrutiva fora do repo, achado crítico de segurança
sem correção, 3 ciclos de correção sem sucesso) segue a regra de Parada da seção "Modo autônomo".
