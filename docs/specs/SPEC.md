# SPEC
Escrita: Maestro (com o Analista nos exemplos). Modo autônomo: Gate 1 pelo Maestro (AGENTS.md).
Feature: Rodada 1 — Fundação · Branch: feat/rodada-1-fundacao · Status: APROVADA (Gate 1 pelo Maestro, modo autônomo, 2026-12-08)

## Objetivo
Esqueleto do PampaSentinel rodando de ponta a ponta em dev: infra no compose, três processos (API, worker, scheduler)
subindo vazios, login real pelo Keycloak até o app shell, e os gates de qualidade do AGENTS.md rodando localmente.
Nenhuma regra de negócio.

## Usuários e contexto
- Quem usa nesta rodada: o desenvolvedor (agente ou Gustavo) que sobe o ambiente, e um usuário de dev da defesa civil
  que faz login e vê o app shell vazio.
- Fonte: docs/roadmap.md (Rodada 1), docs/arquitetura.md §§2, 5, 10, 12, 13, 15; D4, D5, D7, D8, D10, D12 do vault.

## Escopo
- Dentro:
  - Scaffold de backend/ (contextos vazios na forma do AGENTS.md §Estrutura), frontend/, mocks/ (só a pasta e o README)
    e infra/, com os comandos do AGENTS.md §Comandos funcionando com esses nomes.
  - infra/compose.yml: Postgres com PostGIS e pgvector, RabbitMQ, Redis e Keycloak, com healthcheck, nas portas da D12.
  - Realm do Keycloak versionado em JSON e importado no boot; usuário de dev criado a partir do .env (sem senha no repo).
  - Migração versionada mínima: schemas por contexto, roles de banco e uma tabela-sonda com RLS por organização.
  - API: /health/live, /health/ready e uma rota protegida (GET /api/me) que valida o JWT por JWKS.
  - Worker e scheduler: conectam no RabbitMQ, logam "pronto" e encerram limpos no SIGTERM. Sem consumidor de negócio.
  - SPA: login Authorization Code + PKCE (S256), token só em memória, app shell com as 6 abas vazias no visual do
    DESIGN.md (Visão geral, Alertas, Meteorologia, Hidrologia, Ocorrências, População e vulnerabilidade), logout.
  - Log structlog em JSON com trace_id; OpenTelemetry na API; profile obs (Collector, Prometheus, Loki, Tempo, Grafana).
  - Um comando único que roda todos os gates localmente (lint, format, type-check, testes, cobertura de ramos,
    import-linter, vulture, deptry, knip, pip-audit, pnpm audit, semgrep, gitleaks, trivy).
- Fora: conectores, regras de alerta, telas com dado, chat, RAG, mocks das fontes, plataforma de CI remota, deploy,
  federação LDAP/gov.br, MFA, papéis finos e municípios visíveis (só o mínimo para provar RLS), dashboards do Grafana.

## Critérios de aceite
- [ ] CA-1 — Infra sobe saudável
  Dado um clone limpo com .env copiado do .env.example e preenchido, quando roda
  `docker compose -f infra/compose.yml up -d --wait`, então o comando sai com 0 e `docker compose ps` mostra postgres,
  rabbitmq, redis e keycloak como healthy, publicados em 5442, 5682/15682, 6390 e 8190.
  - Exemplos:
    - `.env` completo e portas 5442, 5682, 15682, 6390 e 8190 livres → `docker compose -f infra/compose.yml up -d
      --wait` sai com 0; `docker compose -f infra/compose.yml ps --format '{{.Service}} {{.Health}}'` → 4 linhas,
      todas `healthy`; `docker compose -f infra/compose.yml port postgres 5432` termina em `:5442` (idem 5682, 15682,
      6390 e 8190 para rabbitmq, redis e keycloak).
    - Logo depois do `up`: `curl -s -o /dev/null -w '%{http_code}'
      http://localhost:8190/realms/<realm>/.well-known/openid-configuration` → 200 (o realm do JSON foi importado).
    - Segundo `up -d --wait` com tudo no ar → sai com 0 e nenhum container é recriado (`docker inspect -f
      '{{.State.StartedAt}}'` de cada serviço igual antes e depois).
  - Cenário adversarial:
    - `.env` com a senha de admin do Keycloak vazia ou ausente → o `up` sai com código ≠ 0 e a mensagem nomeia a
      variável; nenhum Keycloak sobe com senha padrão.
    - Porta 5442 ocupada por outro processo → o `up` sai ≠ 0 citando 5442; nada cai para 5432 nem para outra porta.
    - Senha do usuário de dev: `git grep -F "<valor do .env>"` no repo inteiro → 0 linhas (só o `.env` a tem).
  - Artefato final: saída do `docker compose ps` · conferido por: QA, comando
- [ ] CA-2 — Banco: extensões, schemas, roles e migração idempotente
  Quando a migração roda (comando definido no Design), então `SELECT extname FROM pg_extension` lista postgis e
  vector; existem os schemas ingestao, dados, alertas, conhecimento e assistente, cada um com role própria; a role da
  aplicação não é dona das tabelas; rodar a migração duas vezes não muda nada nem falha.
  - Exemplos:
    - Banco recém-criado, migração uma vez → sai com 0; `psql -Atc "SELECT extname FROM pg_extension WHERE extname
      IN ('postgis','vector') ORDER BY 1"` → 2 linhas, `postgis` e `vector`.
    - `SELECT count(*) FROM pg_namespace WHERE nspname IN ('ingestao','dados','alertas','conhecimento','assistente')`
      → 5; `SELECT count(DISTINCT nspowner) FROM pg_namespace WHERE nspname IN (os mesmos 5)` → 5 (uma role por
      schema; ver Q-CA2-1).
    - `SELECT count(*) FROM pg_tables WHERE tableowner = '<role da aplicação>'` → 0.
    - Segunda execução → sai com 0; `pg_dump --schema-only` antes e depois → `diff` com 0 linhas; a tabela de
      versões da migração tem o mesmo número de linhas.
  - Cenário adversarial:
    - Migração morta no meio (SIGKILL durante a execução) e rodada de novo → sai com 0 e o `pg_dump --schema-only`
      fica igual ao de uma execução limpa.
    - Role da aplicação tenta `CREATE TABLE dados.x (id int)` → erro de permissão (`psql -v ON_ERROR_STOP=1` sai
      ≠ 0); quem cria tabela é só a migração.
  - Artefato final: saída do psql · conferido por: QA, comando
- [ ] CA-3 — RLS por organização na tabela-sonda
  Dada a tabela-sonda com linhas de duas organizações, quando a API (role da aplicação) abre a transação com
  SET LOCAL da organização A, então só vê as linhas de A; sem SET LOCAL, vê 0 linhas; com a role da aplicação não
  consegue desligar a política.
  - Exemplos:
    - Sonda com 3 linhas da org A e 2 da org B (inseridas pelo dono no fixture). Role da aplicação, `BEGIN; SET
      LOCAL <variável de org> = '<A>'; SELECT count(*) FROM <sonda>` → 3; com B → 2; com uma org C sem linhas → 0,
      sem erro.
    - Mesma role, transação sem SET LOCAL → `count(*)` = 0.
    - Role da aplicação: `ALTER TABLE <sonda> DISABLE ROW LEVEL SECURITY` → erro (não é dona); `SET row_security =
      off` seguido do SELECT → erro, nenhuma linha devolvida.
  - Cenário adversarial:
    - Vazamento pelo pool: com o pool forçado a 1 conexão, a transação 1 faz SET LOCAL de A, conta 3 e faz COMMIT;
      a transação 2, na mesma conexão e sem SET LOCAL, conta 0 (não 3).
    - Org vazia (`''`) ou malformada (`'nao-e-uuid'`) no SET LOCAL → 0 linhas ou erro; nunca 5 (ver Q-CA3-1).
    - Org A, `SELECT * FROM <sonda> WHERE org = '<B>'` → 0 linhas (filtrar explicitamente por B não fura a política).
  - Artefato final: teste de integração com Postgres real · conferido por: QA, comando
- [ ] CA-4 — Health de vida e de prontidão
  /health/live devolve 200 sempre que o processo responde. /health/ready devolve 200 com o estado de postgres,
  rabbitmq e redis quando todos respondem, e 503 nomeando a dependência quando uma está fora; volta a 200 quando ela
  volta, sem reiniciar a API.
  - Exemplos:
    - Tudo no ar → `curl -s -w '%{http_code}' http://localhost:8040/health/live` → 200; `/health/ready` → 200 com
      postgres, rabbitmq e redis, cada um como ok.
    - `docker compose -f infra/compose.yml stop redis` → `/health/ready` → 503, corpo com redis fora e postgres e
      rabbitmq ok; `/health/live` continua 200.
    - `docker compose -f infra/compose.yml start redis` e healthy → `/health/ready` volta a 200 em até 30 s, com o
      mesmo PID dono da porta 8040 antes e depois (`ss -ltnp | grep :8040`).
    - O mesmo ciclo para postgres e para rabbitmq: 3 casos, um por dependência.
  - Cenário adversarial:
    - Dependência travada, não parada: `docker compose -f infra/compose.yml pause postgres` → `/health/ready` responde
      503 nomeando postgres em até 5 s (`curl --max-time 10` sai com 0, não com 28); `/health/live` responde 200 em
      menos de 1 s (ver Q-CA4-1).
    - Redis e rabbitmq parados ao mesmo tempo → 503 nomeando os dois.
  - Artefato final: curl com status e corpo · conferido por: QA, comando (parando e subindo o container)
- [ ] CA-5 — Rota protegida valida o JWT
  GET /api/me devolve 401 sem token e com token inválido (assinatura adulterada, expirado, iss ou aud errados, alg
  none) e 200 com token emitido pelo Keycloak do compose, devolvendo ao menos sub, nome de usuário e papéis.
  - Exemplos (todos com `curl -s -w '%{http_code}' http://localhost:8040/api/me`):
    - Sem header Authorization → 401.
    - `Authorization: Bearer <access token do Keycloak do compose para o usuário de dev>` → 200; corpo JSON com `sub`
      igual ao `sub` do token decodificado, nome de usuário igual ao do `.env` e papéis como lista.
    - O mesmo token com 1 caractere da assinatura trocado → 401.
    - Token com `exp` = agora − 60 s (gerado pelo teste ou com lifespan curto no realm) → 401.
    - Token assinado por chave RSA gerada em memória pelo teste, com `iss` e `aud` corretos → 401 (chave fora do JWKS).
    - `iss` de outro realm (ex.: master) → 401; `aud` diferente da esperada pela API → 401.
    - Header `alg: none` sem assinatura → 401; `alg: HS256` assinado com a chave pública do realm como segredo → 401.
  - Cenário adversarial:
    - `Authorization: Basic …`, `Bearer` sem token e token `abc` → 401 nos três; nunca 500.
    - Token com `kid` que não está no JWKS → 401, nunca 500 (ver Q-CA5-1).
    - Token válido do usuário de dev depois de o Keycloak sair do ar → resposta definida em Q-CA5-1; nunca 500.
  - Artefato final: testes da API + curl com token real · conferido por: QA e Segurança
- [ ] CA-6 — Login de ponta a ponta no navegador
  Um E2E Playwright abre http://localhost:5173 sem sessão, é levado ao Keycloak, faz login com o usuário de dev e vê o
  app shell com as 6 abas e o nome do usuário; o fluxo usa code + PKCE S256; nenhum token fica em localStorage,
  sessionStorage nem cookie do domínio do app; logout volta à tela de login; senha errada mostra o erro do Keycloak.
  - Exemplos:
    - Contexto novo do navegador em http://localhost:5173 → a URL vai para
      `localhost:8190/realms/<realm>/protocol/openid-connect/auth` com `response_type=code`,
      `code_challenge_method=S256` e `code_challenge` de 43 caracteres; login com usuário e senha do `.env` → volta
      a 5173 com as 6 abas (Visão geral, Alertas, Meteorologia, Hidrologia, Ocorrências, População e
      vulnerabilidade) e o nome do usuário no cabeçalho (qual nome: Q-CA6-1).
    - Depois do login: nenhum valor de `localStorage` nem de `sessionStorage` contém `eyJ` (0 ocorrências); nenhum
      cookie da app contém `eyJ` (filtro dos cookies do Keycloak: Q-CA6-3).
    - Clicar em Sair → formulário de senha do Keycloak visível; abrir 5173 de novo → pede a senha outra vez (a
      sessão SSO acabou; Q-CA6-4).
    - Senha errada → continua no Keycloak com a mensagem de erro dele; nenhuma resposta 200 de /api/me.
    - Tab até a primeira aba e seta para a direita → o foco vai para a segunda aba, com foco visível.
  - Cenário adversarial:
    - F5 com a sessão aberta (o token em memória some) → comportamento de Q-CA6-2; nunca tela em branco nem erro.
    - Voltar do navegador depois do logout → não mostra o app shell com o nome do usuário.
    - Callback forjado: abrir `http://localhost:5173/?code=abc&state=xyz` (state que o app não gerou) → não entra
      no app shell e nenhuma chamada a /api/me devolve 200.
  - Artefato final: app shell no navegador · conferido por: QA, E2E com captura
- [ ] CA-7 — Três processos sobem e descem limpos
  Com a infra no ar, os comandos do AGENTS.md sobem API (8040), worker e scheduler; worker e scheduler logam em JSON
  que estão prontos e conectados ao RabbitMQ; SIGTERM encerra cada um com código 0 em até 10 s.
  - Exemplos:
    - Infra no ar → `uv run python -m app.worker > w.log 2>&1 & PID=$!`; em até 10 s, `w.log` tem a linha de pronto
      com a conexão ao RabbitMQ, e todas as linhas passam em `jq -e .`; `kill -TERM $PID; wait $PID` → código 0, com
      no máximo 10 s entre o kill e o fim (medido com `date +%s.%N`).
    - O mesmo para `uv run python -m app.scheduler`.
    - Com worker e scheduler no ar, `GET http://localhost:15682/api/connections` → 2 conexões; depois dos dois
      SIGTERM → 0.
    - API: `uv run uvicorn app.main:app --port 8040` → `/health/live` 200; SIGTERM no PID dono da porta → código 0
      em até 10 s (se a API entra no CA: Q-CA7-1).
  - Cenário adversarial:
    - SIGTERM 0,5 s depois do start, ainda conectando → código 0 em até 10 s e `pgrep -f '[a]pp.worker'` vazio.
    - RabbitMQ parado quando o worker sobe → comportamento de Q-CA7-2; o log continua JSON (nenhuma linha reprovada
      por `jq -e .`, nenhum traceback em texto puro).
    - A senha do RabbitMQ do `.env` nos logs dos três processos → `grep -c` = 0 (sem URL `amqp://usuário:senha@`).
  - Artefato final: logs e códigos de saída · conferido por: QA, script
- [ ] CA-8 — Gates locais limpos e que mordem
  O comando único de gates sai com 0 no branch; o import-linter falha quando um teste injeta import de
  infrastructure/ em domain/; o gitleaks falha quando um segredo falso é posto numa cópia; a cobertura de ramos tem
  piso por pacote declarado na config.
  - Exemplos:
    - Branch limpo → o comando único sai com 0 e a saída mostra cada um dos 14 gates do escopo com resultado OK.
    - Teste de mordida em cópia (`git worktree add`): um módulo de `app/ingestao/domain/` ganha
      `from app.ingestao.infrastructure import <x>` → `uv run lint-imports` sai ≠ 0 nomeando o contrato e o módulo.
    - Cópia com um arquivo novo contendo uma chave falsa no formato de chave da AWS, montada pelo teste em tempo de
      execução (nunca escrita no repo nem nesta SPEC) → gitleaks sai ≠ 0 com arquivo e linha.
    - A config de cobertura tem um piso declarado para cada pacote (Q-CA8-1); numa cópia em que um pacote cai
      abaixo do piso, o gate de cobertura sai ≠ 0 nomeando o pacote.
  - Cenário adversarial:
    - Um gate do meio falha (ex.: vulture acha uma função morta) e os seguintes passam → o código de saída final é
      ≠ 0 e a saída diz qual gate falhou (falha não é engolida por pipe nem `|| true`).
    - Ferramenta ausente (sem semgrep instalado e sem Docker para a imagem) → sai ≠ 0 dizendo qual falta; nunca
      "pulado" com 0.
    - Depois dos testes de mordida, `git status --porcelain` é igual ao de antes e a cópia foi removida.
  - Artefato final: saída do comando de gates · conferido por: QA e Revisor, comando
- [ ] CA-9 — Observabilidade com trace_id
  Toda linha de log da API é JSON com trace_id; nenhum log contém o header Authorization nem o token. Com
  `--profile obs`, uma requisição à API aparece como métrica com a rota no Prometheus e como linha no Loki cujo
  trace_id existe no Tempo.
  - Exemplos:
    - API com o stdout em arquivo; `curl -H "Authorization: Bearer $TOKEN" /api/me` (200) e `/health/live` → todas
      as linhas do log passam em `jq -e 'has("trace_id")'`; `grep -cF "$TOKEN"` → 0; `grep -c 'Bearer'` → 0.
    - Com `--profile obs`, 1 requisição a /api/me → em até 60 s (Q-CA9-2): a consulta ao Prometheus pela métrica de
      requisições com a rota `/api/me` devolve ≥ 1 série com valor ≥ 1; `query_range` no Loki pelo serviço da API
      devolve ≥ 1 linha da rota; o `trace_id` dessa linha em `GET /api/traces/<trace_id>` do Tempo → 200 com ≥ 1
      span.
  - Cenário adversarial:
    - Token com assinatura adulterada (401) e token expirado (401) → os mesmos greps dão 0; nenhum traceback com os
      headers.
    - Nome de usuário do `.env` nos logs → `grep -cF` = 0 (usuário só em hash, arquitetura §13).
    - `GET /api/me/<id aleatório>` (404) → nenhuma série no Prometheus com o id cru no rótulo de rota (Q-CA9-1).
  - Artefato final: consultas às APIs do Prometheus, Loki e Tempo · conferido por: QA, script

- [ ] CA-10 — Login do Keycloak no tema do app (pedido do Gustavo, 2026-12-08)
  A tela de login do realm pampasentinel (e as de erro, senha errada e logout) usa um tema próprio com os tokens do
  DESIGN.md: cores (verde de ação), tipografia e espaçamentos do app, faixa tricolor no topo, nome PampaSentinel, em
  pt-BR (P-4). O tema é versionado em infra/keycloak/themes/ e montado no boot; os valores dos tokens não são
  copiados à mão: um teste compara as variáveis do tema com o tokens.css do front (fonte única).
  - Exemplos: GET da página de login → o HTML referencia o CSS do tema; a cor computada do botão Entrar é o verde de
    ação do DESIGN.md; o título mostra "PampaSentinel" e não "pampasentinel"; senha errada → mensagem em pt-BR no
    mesmo tema.
  - Cenário adversarial: token do tokens.css alterado numa cópia → o teste de paridade falha nomeando a variável;
    janela de 360 px → formulário sem rolagem horizontal; navegação só por teclado → foco visível (mesma regra do CA-6).
  - Artefato final: tela de login no navegador · conferido por: QA, Playwright com captura em 1440 e 360 px

## Requisitos não funcionais
- Segurança: PKCE S256; token em memória; CORS só da origem do front de dev; JWT validado por JWKS com iss, aud, exp
  e algoritmo fixo; nenhum segredo no repo (gitleaks limpo); Keycloak de dev com senha de admin vinda do .env.
- Acessibilidade: abas navegáveis por teclado (setas e Tab), html lang="pt-BR", foco visível.
- Visual: cores, tipografia e espaçamentos do DESIGN.md (D4), incluindo a faixa tricolor do cabeçalho.
- Recursos: medir a memória da pilha sem obs e com obs (docker stats) e registrar o número medido na ENTREGA.
- Funções com até 50 linhas; regra de dependência do AGENTS.md verificada pelo import-linter.

## Restrições e premissas
- Comandos, portas, estrutura e convenções do AGENTS.md valem como contrato.
- [PREMISSA] semgrep, gitleaks e trivy podem rodar por imagem Docker se não estiverem instalados na máquina.
- [PREMISSA] Imagem do Postgres com PostGIS e pgvector: imagem pronta ou Dockerfile próprio, decidido no Design.
- Sem remoto: nada de push; os gates rodam localmente.
- Toda versão de imagem e de biblioteca com contrato citado (skill contrato-externo) quando a configuração depende dela.

## Riscos e perguntas em aberto
- Memória: 11 GB disponíveis (2026-12-08); Keycloak mais a pilha obs pode apertar. Mitigação: obs opcional.
- Tempo de boot do Keycloak pode estourar o --wait. Mitigação: healthcheck com start_period.
- Forma do contexto identidade: definida no Design desta rodada (validação do JWT mora nele).
- Perguntas do Analista (R1-SPEC-EX). [produto] muda o que o usuário vê; recomendação entre parênteses.
  DECIDIDO pelo Maestro (modo autônomo, 2026-12-08): todas valem com a recomendação entre parênteses e fazem parte
  dos CAs. As [produto] estão em PERGUNTAS DE PRODUTO (P-1 a P-3). Q-CA2-2 e Q-CA5-2 são fechadas no Design (DECISÕES).
  Q-CA6-3 está FECHADA: Keycloak em localhost:8190; o CA-6 proíbe token em cookie emitido pelo app; cookies com path
  iniciando em /realms/ (sessão do próprio Keycloak) não contam.

## Ajustes do Gate 1 (REV-R1-SPEC-1 a 14) — prevalecem sobre os exemplos acima
- CA-1 (1): o comando é `docker compose --env-file .env -f infra/compose.yml up -d --wait --wait-timeout 180`
  (.env na raiz). O AGENTS.md §Comandos é alinhado no fechamento. Na fixture do adversarial do git grep, senha não
  trivial.
- CA-2 (2): a role da aplicação (API) é distinta das 5 roles donas de schema: sem posse de schema nem de tabela, sem
  SUPERUSER e sem BYPASSRLS. (8): migração morta: segurar um lock em transação paralela, confirmar em
  pg_stat_activity que a migração espera, SIGKILL, liberar o lock, rodar de novo → sai 0 e diff do
  `pg_dump --schema-only` contra execução limpa = 0 linhas.
- CA-3 (9): com SET LOCAL de A, INSERT de linha de A → 1 linha; INSERT de linha de B → erro de política de RLS
  ("new row violates row-level security policy"), não "permission denied for table". Vazamento: nunca > 0 linhas.
- CA-4 (10): `curl -s --max-time 5 -w '
%{http_code} %{time_total}
' http://localhost:8040/health/ready` com
  postgres pausado → exit 0, 503, time_total ≤ 5,0, corpo só com nome e estado das dependências (sem host, porta,
  traceback); depois unpause → 200.
- CA-5 (3): (a) pytest com chave RSA gerada em memória e JWKS local, assinatura válida: exp = agora − 60 s, iss
  errado, aud errada, alg none e HS256 com a chave pública → 401. (b) curl contra API + Keycloak real: sem token →
  401; token do usuário de dev → 200; 1 caractere adulterado → 401; token de outro client sem o audience mapper (aud
  account) → 401; kid desconhecido → 401; Keycloak parado com JWKS em cache → 200 com token válido. Como o curl obtém
  o token sem password grant no client do SPA: Design. (11) CORS: OPTIONS /api/me com Origin http://localhost:5173 →
  permitido; com Origin http://evil.example → sem Access-Control-Allow-Origin.
- CA-6 (4): foco visível = `toBeFocused()` na segunda aba e, no elemento ativo, outlineStyle ≠ none e outlineWidth
  ≥ 2 px, ou boxShadow ≠ none. (11) a rota de callback é a definida no Design; o Playwright confere
  html lang="pt-BR".
- CA-7 (5): (a) o comando do AGENTS.md (com --reload) sobe a API e /health/live → 200; (b) o teste de SIGTERM roda
  `uv run uvicorn app.main:app --port 8040` (sem --reload) e manda o sinal ao PID raiz. Conexões: com só worker e
  scheduler conectados (API parada), `curl -sf -u "$RABBITMQ_USER:$RABBITMQ_PASS" http://localhost:15682/api/connections
  | jq length` → 2; depois dos dois SIGTERM, em até 10 s → 0. (12) SIGTERM durante o retry: RabbitMQ parado, esperar a
  primeira linha JSON de retry, SIGTERM → código 0 em até 10 s e `pgrep -f '[a]pp.worker'` vazio.
- CA-8 (6): são 15 gates (os 14 do escopo + pnpm build); os testes de integração exigem a infra no ar, e o comando
  diz isso quando ela não está. Todo contexto de app/ tem piso de cobertura de ramos > 0 % na config; pacote com 0
  linhas executáveis passa explicitamente (sem falhar por "No data"); o teste de mordida injeta ramos não cobertos
  num contexto e prova saída ≠ 0 nomeando o pacote. (13) o comando roda todos os gates sem parar no primeiro que
  falha; ferramenta ausente é simulada com PATH sem semgrep e DOCKER_HOST=unix:///nonexistent e sai ≠ 0 (nunca skip).
- CA-9 (7): stdout e stderr no mesmo arquivo (`> api.log 2>&1`); toda linha passa em jq -e 'has("trace_id")' e
  toda linha de requisição HTTP em jq -e '.trace_id | type == "string" and test("^[0-9a-f]{32}$")'; grep -cF
  "$TOKEN" → 0; grep -ic authorization → 0; grep -cE 'Bearer [A-Za-z0-9._-]+' → 0. (14) portas de Collector,
  Prometheus, Loki, Tempo e Grafana: Design, fora das portas já usadas na máquina.
- RNF "funções com até 50 linhas": conferido pelo Revisor na lente de corretude, fora dos gates automáticos.
- Gate 2 (Maestro, 2026-12-08, riscos 1 e 2 da DECISÕES): CA-9 mede a API com `uv run uvicorn app.main:app --port
  8040` (sem --reload; com --reload, 4 linhas do supervisor saem em texto). CA-7: no SIGTERM, a API pode sair com 143
  (uvicorn 0.56 reenvia o sinal a si mesmo) desde que o log tenha `encerrado` e a porta 8040 fique livre em até
  10 s; worker e scheduler saem com 0.
  - Q-CA1-1: tempo máximo do `up -d --wait` no primeiro boot (import do realm). (180 s, medido e registrado.)
  - Q-CA2-1: "cada um com role própria" quer dizer role dona do schema? Role de um contexto lê outro schema? (Dona
    do schema; sem USAGE em schema alheio: role de ingestao num SELECT em dados → erro de permissão.)
  - Q-CA2-2: em que schema fica a tabela-sonda, e a "role da aplicação" é uma só para a API ou a do contexto?
    (Decidir no Design; os exemplos de CA-2 e CA-3 usam `<role da aplicação>`.)
  - Q-CA3-1: org vazia ou malformada no SET LOCAL dá 0 linhas ou erro? (Os dois aceitos; o teste exige não vazar.)
    Também: a política vale para escrita (WITH CHECK)? (Sim: inserir linha de B com SET LOCAL de A → erro.)
  - Q-CA4-1: limite de tempo do /health/ready com dependência travada. (503 em até 5 s; o CA só fala de parada.)
    Corpo do ready só com nome e estado, sem host, porta nem mensagem de exceção? (Sim.)
  - Q-CA5-1: Keycloak fora com JWKS já em cache: token válido segue 200? kid desconhecido nesse caso dá 401 ou 503?
    (200 com cache; kid desconhecido → 401; nunca 500.) Tolerância de relógio no exp? (Até 30 s.)
  - Q-CA5-2: o access token padrão do Keycloak traz `aud` = `account`; qual `aud` a API exige (client da API com
    audience mapper)? Sem isso, o 200 de CA-5 exige aceitar `account`, o que enfraquece a checagem. (Mapper.)
  - Q-CA6-1 [produto]: nome no cabeçalho: `name` ("Maria Souza") ou `preferred_username` ("maria.souza")? (`name`,
    caindo para `preferred_username` se vazio.)
  - Q-CA6-2 [produto]: F5 com a sessão aberta: volta ao app shell sem pedir senha (sessão SSO do Keycloak) ou pede
    login? (Volta sem senha em até 5 s.)
  - Q-CA6-3: app (localhost:5173) e Keycloak (localhost:8190) dividem cookies, que não separam por porta; o
    `KEYCLOAK_IDENTITY` (um JWT) aparece como cookie "do domínio do app" e reprova o CA-6. (O E2E ignora cookies com
    path `/realms/`, ou o Keycloak responde em 127.0.0.1:8190; decidir no Design.)
  - Q-CA6-4 [produto]: o Sair encerra a sessão SSO no Keycloak (RP-initiated logout)? Se não, "volta à tela de login"
    vira login automático no F5. (Sim, encerra.)
  - Q-CA7-1: "SIGTERM encerra cada um" vale também para a API? (Sim, os três processos.)
  - Q-CA7-2: worker ou scheduler sem RabbitMQ no start: retry com backoff ou sair ≠ 0? (Retry com backoff, log JSON,
    SIGTERM durante o retry sai com 0.)
  - Q-CA8-1: quais pacotes têm piso de cobertura de ramos e com qual valor? (Um por contexto de `app/`; valor no
    Design.) O comando único inclui `pnpm build` e os testes de integração que pedem o compose no ar? (Sim, os dois;
    o roadmap pede build.)
  - Q-CA9-1: "a rota" na métrica é o template, nunca o caminho cru? (Template.) Q-CA9-2: prazo para a requisição
    aparecer no Prometheus, no Loki e no Tempo. (60 s.)