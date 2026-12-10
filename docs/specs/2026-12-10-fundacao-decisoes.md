# DECISÕES
Escrita: Arquiteto (ou o Maestro, numa rodada sem Arquiteto). Recrutas leem só as seções citadas no cartão.

## Visão geral
Rodada 1 — Fundação. Escrita pelo Arquiteto em 2026-12-08. Decisões novas: D14 a D23 (o vault vai até D13).
Conferida contra a SPEC aprovada no Gate 1, com os ajustes REV-R1-SPEC-1 a 14. Perguntas que a SPEC deixou para o
Design: Q-CA2-2 (D16) e Q-CA5-2 (D18). Duas lacunas da SPEC, decididas pelo Maestro no Gate 2: Riscos, itens 1 e 2.

A rodada monta o esqueleto: quatro serviços de infra no compose, três processos da mesma base (API, worker e
scheduler) e uma SPA que faz login no Keycloak e mostra o app shell. Não há regra de negócio.
- O código transversal (config, log, banco, saúde, erros, telemetria) mora em `app/plataforma/`, e `identidade` é
  enxuto: valida o JWT por JWKS e expõe `Principal` e a dependência `principal_atual` (D14).
- O banco nasce por migração Alembic com SQL explícito, rodada à parte com o superusuário. A aplicação conecta como
  `pampa_app`, que não é dona de nada, não faz DDL e não tem BYPASSRLS (D15, D16).
- Um `.env` só, na raiz, serve o compose, o backend e o front (D19). `make gates` roda todos os gates (D20).
- Três faixas em pastas separadas, sem floor: A em `backend/`, B em `frontend/`, C em `infra/` e na raiz.

```text
navegador ── code + PKCE S256 ──► Keycloak :8190  (realm pampasentinel, client pampasentinel-web)
   SPA :5173, token só em memória
      └── GET /api/me com Bearer ──► API :8040 ── JWKS ──► Keycloak
                                      ├── pampa_app + set_config local ──► Postgres :5442 (RLS)
                                      ├── PING ──► Redis :6390      conexão ──► RabbitMQ :5682
                                      └── OTLP HTTP :4348 ──► Collector ──► Tempo, Prometheus, Loki ──► Grafana
                                                                           (só com o profile obs)
worker e scheduler ──► RabbitMQ :5682   (conectam, logam "pronto", saem com 0 no SIGTERM)
alembic upgrade head (pampa_admin) ──► Postgres: extensões, schemas, roles e a tabela-sonda com RLS
```

## Contratos
Curtos: rota, campos e erros. O texto completo vai para o documento de contratos do projeto (ver AGENTS.md).

### API (base `http://localhost:8040`)
Erro, em toda rota fora de `/health/*` (D23):
`{"codigo": "<snake_case estável>", "mensagem": "<pt-BR>", "trace_id": "<32 hex>"}`.

| Rota | 200 | Erros |
|------|-----|-------|
| `GET /health/live` | `{"status":"ok"}`; não toca em dependência | nenhum |
| `GET /health/ready` | `{"status":"ok","dependencias":{"postgres":"ok","rabbitmq":"ok","redis":"ok"}}` | 503 com o mesmo corpo, `"status":"indisponivel"` e `"falha"` em cada dependência fora |
| `GET /api/me`, com `Authorization: Bearer <access token>` | `{"sub","usuario","nome","papeis","organizacao_id"}` | 401 `nao_autenticado`, 401 `token_invalido` |

`/health/ready`
- Cada verificação é uma operação real, numa conexão própria e curta, com limite de 2 s para a verificação inteira
  (conectar e operar), as três em paralelo: Postgres conecta como `pampa_app` e roda `SELECT 1`; Redis `PING`;
  RabbitMQ abre e fecha uma conexão AMQP.
- Dependência travada (container pausado) estoura o limite de 2 s e vira `falha`: a resposta sai em menos de 5 s
  (Q-CA4-1).
- Sem cache e sem estado guardado: a resposta é a da hora, e por isso volta a 200 sem reiniciar a API.
- Não usa o pool: o pool tem espera própria de reconexão (de memória), e o CA-4 pede a volta a 200 em até 30 s.
- O corpo só diz `ok` ou `falha`, sem host, porta nem mensagem de exceção. O erro da dependência vai para o log.
- A API não mantém conexão aberta com o RabbitMQ (o CA-7 conta as conexões do worker e do scheduler).

`/api/me`

| Campo | Origem no token | Regra |
|-------|-----------------|-------|
| `sub` | `sub` | texto |
| `usuario` | `preferred_username` | texto; exigido |
| `nome` | `name` | ausente ou vazio, repete `usuario` (Q-CA6-1) |
| `papeis` | `realm_access.roles` | só os papéis reconhecidos (nesta rodada, `operador`), em ordem alfabética; pode ser `[]` |
| `organizacao_id` | `organizacao_id` | UUID em texto; ausente ou malformado vira `null` |

Validação do token (dono: `app/identidade/token.py`)
- `alg` fixo em RS256, numa lista de um item. `none` e HS256 caem aqui.
- Assinatura pela chave do `kid`, buscada no JWKS: `PyJWKClient(OIDC_JWKS_URL, cache_keys=True, timeout=3)`.
- `iss` igual a `OIDC_ISSUER`; `aud` contém `OIDC_AUDIENCE`; `exp` com folga de 30 s (Q-CA5-1), então token vencido
  há 60 s é recusado.
- Claims exigidas: `sub`, `exp`, `iss`, `aud`, `preferred_username`.
- Chave já vista fica em memória, por `kid` (`cache_keys`): com o Keycloak fora do ar, token válido de chave conhecida
  segue 200 (Q-CA5-1).
- `kid` desconhecido: o cliente busca o JWKS de novo, no máximo uma vez a cada 30 s (`cooldown_duration`, o padrão), e
  sem achar a chave a resposta é 401.
- JWKS fora do ar e chave não conhecida: 401 `token_invalido`. A rota nunca responde 5xx por causa do token
  (Q-CA5-1).
- 401 `nao_autenticado`: sem o header, com outro esquema (`Basic`) ou `Bearer` sem token. Header de resposta
  `WWW-Authenticate: Bearer`.
- 401 `token_invalido`: qualquer falha acima. Header `WWW-Authenticate: Bearer error="invalid_token"`. O corpo não diz
  o motivo; o log diz (`motivo`: `assinatura`, `expirado`, `iss`, `aud`, `alg`, `claim_ausente`, `malformado`,
  `kid_desconhecido`, `jwks_indisponivel`), sem o token.
- Conferido no PyJWT 2.15.1 instalado: os padrões `cache_keys=False`, `lifespan=300`, `timeout=30` e
  `cooldown_duration=30`; com `cache_keys=True`, `get_signing_key` fica num cache por `kid`; `kid` sem chave levanta
  `PyJWKClientError`, e falha de rede, `PyJWKClientConnectionError` (subclasse da primeira).

Demais respostas: 404 `nao_encontrado`; 405 `metodo_nao_permitido`; 500 `erro_interno`, sem stack no corpo. O 422
fica para a primeira rota com entrada (rodada 2).

CORS: origens de `CORS_ORIGENS` (separadas por vírgula; no `.env.example`, `http://localhost:5173`), método `GET`,
headers `Authorization` e `Content-Type`, sem credenciais. O preflight (`OPTIONS /api/me`) dessa origem é aceito;
origem fora da lista não recebe `Access-Control-Allow-Origin`.

### Log (uma linha JSON por evento, no stdout; dono: `app/plataforma/log.py`)

| Campo | Quando | Valor |
|-------|--------|-------|
| `timestamp` | sempre | ISO 8601 em UTC |
| `level` | sempre | `debug`, `info`, `warning`, `error`, `critical` |
| `event` | sempre | nome curto e estável: `pronto`, `encerrado`, `http_requisicao`, `token_recusado`, `rabbitmq_indisponivel` |
| `logger` | sempre | nome do logger |
| `servico` | sempre | `pampasentinel-api`, `pampasentinel-worker` ou `pampasentinel-scheduler` |
| `trace_id`, `span_id` | sempre presentes | 32 e 16 hex dentro de uma requisição; `null` fora dela (boot, encerramento, worker, scheduler) |
| `metodo`, `rota`, `status`, `duracao_ms` | evento `http_requisicao`, um por requisição | `rota` é o modelo da rota (`/api/me`); requisição que não casa com rota (404) leva `rota: null`, nunca o caminho cru (Q-CA9-1) |
| `usuario_hash` | requisição autenticada | 16 hex do SHA-256 do `sub` |

- Proibido em qualquer campo: header `Authorization`, token ou parte dele, senha, `sub` em claro, nome de usuário,
  nome, e-mail e query string.
- A palavra `authorization` não aparece em nenhuma linha, em maiúscula ou minúscula: o CA-9 confere com `grep -ic`.
  Nome de evento e de campo não a usam.
- Nada sai em texto, nem no stderr: exceção não tratada (`sys.excepthook` e o handler de exceção do loop) e aviso do
  Python (`logging.captureWarnings`) viram linha JSON.
- O `trace_id` vem do span corrente do OpenTelemetry. O SDK de trace fica sempre ligado, com ou sem o profile `obs`.
- Alcance, medido com uvicorn 0.56.0: o app troca os handlers de `uvicorn`, `uvicorn.error` e `uvicorn.access` ao ser
  importado, e toda linha do processo que atende requisição sai em JSON. Com `--reload`, 4 linhas do processo
  supervisor do uvicorn saem em texto, antes de o app existir. Ficam fora deste contrato (Riscos, item 1).
- O log de acesso do uvicorn fica desligado; a linha `http_requisicao` é a única por requisição.
- O `uv run` escreve no stderr quando precisa instalar ou sincronizar o ambiente (de memória). Antes de medir log,
  rode `uv sync`.

### Processos (CA-7)
`uv run python -m app.worker` e `uv run python -m app.scheduler`:
1. Configuram o log e conectam no RabbitMQ, uma conexão por processo. Sem resposta, tentam de novo com espera
   crescente, de 1 s até 10 s (evento `rabbitmq_indisponivel` a cada tentativa).
2. Logam `pronto`, com `rabbitmq: "conectado"`.
3. No SIGTERM ou no SIGINT, fecham a conexão, logam `encerrado` e saem com código 0 em até 10 s, também quando o
   sinal chega durante a espera da conexão.

- Nenhuma fila e nenhuma exchange são declaradas nesta rodada.
- A senha do RabbitMQ não entra em URL: `aio_pika.connect_robust` recebe `host`, `port`, `login`, `password` e
  `virtualhost` separados (parâmetros conferidos no aio-pika 10.2.3 instalado). O CA-7 conta a senha no log e
  espera 0.
- Medido com um processo de teste: o `uv run` repassa o SIGTERM ao filho e devolve o código de saída dele (0).

API (`uv run uvicorn app.main:app --port 8040`):
- O lifespan loga `pronto` na subida e `encerrado` na descida.
- No SIGTERM, o uvicorn faz o shutdown limpo e o processo termina em menos de 1 s (medido: 0,2 s).
- O código de saída medido é 143, e não 0: o uvicorn 0.56.0 reenvia o sinal a si mesmo depois do shutdown limpo
  (`Server.capture_signals`, lido no pacote instalado). A SPEC aceita o 143 desde o Gate 2, com `encerrado` no log
  e a porta 8040 livre em até 10 s: Riscos, item 2.

### Front (SPA em `http://localhost:5173`)
- Abas, na ordem, com o rótulo da SPEC e a rota: Visão geral `/visao-geral`, Alertas `/alertas`, Meteorologia
  `/meteorologia`, Hidrologia `/hidrologia`, Ocorrências `/ocorrencias`, População e vulnerabilidade `/populacao`.
  `/` redireciona para `/visao-geral`.
- Rota de callback do login: `/callback` (`redirect_uri` `http://localhost:5173/callback`). Ela troca o `code` pelo
  token e vai, substituindo a entrada do histórico, para a aba pedida antes do login.
- Sem sessão em memória, o app chama `signinRedirect()`, levando o caminho atual no `state`: não existe tela de login
  própria.
- F5 com sessão aberta: o token some da memória, o app refaz o redirecionamento e o Keycloak devolve o usuário à
  mesma aba sem pedir senha, em até 5 s (Q-CA6-2).
- Callback com `state` que o app não gerou: nenhuma sessão é criada; o app começa um login novo.
- Sair: encerra a sessão no Keycloak (`signoutRedirect()`, Q-CA6-4) e limpa a sessão em memória antes de navegar. O
  botão Voltar do navegador não mostra o app shell com o nome.
- O nome na barra superior vem de `GET /api/me` (`nome`). Assim o mesmo E2E prova token, CORS e API.
- Aba vazia mostra só o título da aba, num `h1`. Nenhum texto novo.
- Barra superior nesta rodada: nome do sistema, nome do usuário e o botão "Sair". Organização, botão do chat, painel
  de chat e recolhimento da barra lateral entram nas rodadas que os usam.
- Teclado: a barra lateral é um `tablist` vertical (padrão de abas do WAI-ARIA). Seta para baixo ou para a direita
  vai à próxima aba; para cima ou para a esquerda, à anterior; Home e End vão às pontas. A seta move o foco e ativa a
  aba. Tab sai da lista para o painel.
- Foco visível: `outline` de 2 px ou mais no elemento em foco (o CA-6 mede `outlineWidth`). `html lang="pt-BR"`.
- Configuração do OIDC: D21. Variáveis: D19.

### Infra
- Projeto do compose: `pampasentinel`. Serviços: `postgres`, `rabbitmq`, `redis`, `keycloak`; com `--profile obs`,
  mais `otel-collector`, `prometheus`, `loki`, `tempo` e `grafana`.
- Comando do CA-1, da raiz: `docker compose --env-file .env -f infra/compose.yml up -d --wait --wait-timeout 180`.
  Os outros comandos da SPEC (`ps`, `stop`, `start`, `pause`, `port`) funcionam sem `--env-file` (D19, medido).
- Toda porta publicada só em `127.0.0.1`. Base: 5442, 5682, 15682, 6390 e 8190 (D12). Obs: D22.
- Todo serviço da base tem healthcheck; o `--wait` depende deles. O Keycloak só fica `healthy` depois de importar o
  realm.
- A máquina não tem `psql` nem `pg_dump`. As consultas do CA-2 rodam pelo container:
  `docker compose -f infra/compose.yml exec -T postgres psql -U pampa_admin -d pampasentinel -Atc "<sql>"`.
- Keycloak: realm, client, audience e usuário de dev em D18. Imagem do Postgres: D17.
- Não conferi os nomes das variáveis que cada imagem lê (`POSTGRES_PASSWORD`, `RABBITMQ_DEFAULT_USER` e afins), o
  comando de health do RabbitMQ e do Redis, nem se o usuário criado pela imagem do RabbitMQ entra na API de gerência
  (o CA-7 consulta `/api/connections`). O executor cita a página da imagem.

### Versões dos recursos externos (conferidas em 2026-12-08)

| Recurso | Versão | Fonte |
|---------|--------|-------|
| Postgres, imagem base | `postgis/postgis:18-3.7@sha256:d15ce49573815bae77db4299ef43571efe5cb334eb9002a761492b6ce3f21269` (Debian trixie, Postgres 18.7, PostGIS 3.7.0) | API do Docker Hub e `docker run` local |
| pgvector | pacote `postgresql-18-pgvector` 0.8.7, do repositório PGDG que a imagem já traz | `apt-cache policy` dentro da imagem |
| RabbitMQ | `rabbitmq:4.4.1-management-alpine` | API do Docker Hub |
| Redis | `redis:8.8.5-alpine@sha256:32fb980644407920ae4a8879ae4a92146b118f8efe9f512647f6700bfca01ca4` | API do Docker Hub |
| Keycloak | `quay.io/keycloak/keycloak:26.8.2@sha256:b12c63c23040beff917078db3d32acfefae21383dc96362cd4b47dd7a9e3ec43` | API do quay.io e release 26.8.2 no GitHub |
| Observabilidade | `otel/opentelemetry-collector-contrib:0.166.0`, `prom/prometheus:v3.16.0`, `grafana/loki:3.7.11`, `grafana/tempo:2.10.10`, `grafana/grafana:13.3.2` | API do Docker Hub |
| Scanners | `zricethezav/gitleaks:v8.30.1`, `semgrep/semgrep:1.188.0`, `aquasec/trivy:0.77.0` | API do Docker Hub |
| Python, runtime | fastapi 0.165.2, uvicorn 0.56.0, pydantic-settings 2.16.4, psycopg 3.3.9, psycopg-pool 3.3.3, alembic 1.20.1, PyJWT 2.15.1 com `crypto`, aio-pika 10.2.3, redis 8.2.0, structlog 26.1.0, opentelemetry-sdk 1.46.1, opentelemetry-exporter-otlp-proto-http 1.46.1, opentelemetry-instrumentation-fastapi 0.67b1, opentelemetry-instrumentation-logging 0.67b1 | API JSON do PyPI; a de logging, instalada com `uv` nesta sessão |
| Python, dev | ruff 0.17.6, mypy 2.4.1, pytest 9.2.0, pytest-cov 7.1.0, pytest-asyncio 1.5.0, httpx 0.29.0, import-linter 2.17, vulture 2.16, deptry 0.25.1, pip-audit 2.10.1 | API JSON do PyPI |
| npm, runtime | react e react-dom 19.3.1, react-router 8.5.3, oidc-client-ts 3.5.0, react-oidc-context 3.3.1, @fontsource/ibm-plex-sans 5.3.1, @fontsource/ibm-plex-mono 5.3.2 | `npm view` |
| npm, dev | vite 8.4.1, @vitejs/plugin-react 6.3.1, typescript 6.0.3, vitest e @vitest/coverage-v8 5.1.2, @testing-library/react 16.3.3, jsdom 31.0.1, @playwright/test 1.65.2, eslint 10.16.0, typescript-eslint 8.75.0, knip 6.53.0 | `npm view` |

- TypeScript fica em 6.0.3, e não na 7.0.2 (a mais nova): o `typescript-eslint` 8.75.0 declara
  `typescript >=4.8.4 <6.1.0` (`npm view typescript-eslint peerDependencies`).
- O `react-router` 8.5.3 pede Node 22.22 ou mais novo, e o Vite 8, Node 20.19 ou 22.12 em diante; a máquina tem 24.15.
- O Tempo fica na linha 2.x. A 3.1.1 existe; não li o guia de migração, então não entra.
- OpenUI, MapLibre e LangGraph não entram no lock nesta rodada: sem uso, o knip e o deptry acusam.
- Imagem com digest na tabela: use o digest. Nas outras, o executor resolve o digest ao escrever o compose
  (`docker buildx imagetools inspect <imagem>`) e fixa tag e digest.
- Versão de biblioteca fica fixa no lock (`uv.lock`, `pnpm-lock.yaml`). Se sair um patch durante a rodada, pode subir,
  com registro na ENTREGA.
- Nome de classe, função, flag ou chave de configuração: confira no pacote instalado ou na imagem (`--help`, `.d.ts`,
  `dir()`) antes de usar. O que conferi nesta sessão está dito em cada decisão; o resto está marcado como não conferido.

## Modelo de dados
Banco `pampasentinel` (nome em `DB_NOME`). Tudo abaixo é criado pela migração (D15), nunca por script de init da
imagem.

Roles (do cluster)

| Role | Atributos | Uso |
|------|-----------|-----|
| `pampa_admin` | superusuário, criado pela imagem | só a migração e a carga de dado de teste |
| `ingestao_dono`, `dados_dono`, `alertas_dono`, `conhecimento_dono`, `assistente_dono` | `NOLOGIN` | dono do schema e das tabelas do contexto |
| `pampa_app` | `LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS`, senha de `DB_APP_SENHA` | API, worker e scheduler; não é dona de nada |

- Q-CA2-2, fechada aqui: a role da aplicação é uma só, `pampa_app`, e a tabela-sonda fica no schema `dados`.
- Q-CA2-1: nenhuma role dona tem `USAGE` no schema de outro contexto. `SET ROLE ingestao_dono` seguido de um `SELECT`
  em `dados.sonda_rls` dá erro de permissão.
- A role somente leitura do agente (D10) entra na rodada 3.

Schemas: `ingestao`, `dados`, `alertas`, `conhecimento` e `assistente`, cada um com `AUTHORIZATION <contexto>_dono`.
Extensões `postgis` e `vector` no schema `public`. `identidade` e `plataforma` não têm schema.

Privilégios de `pampa_app`, por schema: `USAGE`, e, por `ALTER DEFAULT PRIVILEGES FOR ROLE <contexto>_dono`,
`SELECT, INSERT, UPDATE, DELETE` nas tabelas e `USAGE, SELECT` nas sequências. Nenhum `CREATE`: `CREATE TABLE dados.x`
como `pampa_app` dá erro de permissão (CA-2).

Revisões (id com até 32 caracteres):
- `0001_base`: extensões, roles (só se não existirem), schemas e privilégios.
- `0002_dados_sonda_rls`: a tabela-sonda, com `SET ROLE dados_dono` antes do DDL e `RESET ROLE` no fim da revisão.
  Assim a tabela nasce com o dono certo e os privilégios padrão valem (eles se aplicam a objeto criado pela role).
  Sem o `RESET ROLE`, o Alembic gravaria `alembic_version` como `dados_dono` e falharia. Comportamento citado de
  memória; o teste de migração é a prova.

```sql
CREATE TABLE dados.sonda_rls (
  id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  organizacao_id uuid NOT NULL,
  rotulo         text NOT NULL
);
ALTER TABLE dados.sonda_rls ENABLE ROW LEVEL SECURITY;
ALTER TABLE dados.sonda_rls FORCE ROW LEVEL SECURITY;
CREATE POLICY sonda_rls_por_organizacao ON dados.sonda_rls FOR ALL
  USING      (organizacao_id = nullif(current_setting('app.organizacao_id', true), '')::uuid)
  WITH CHECK (organizacao_id = nullif(current_setting('app.organizacao_id', true), '')::uuid);
```

Contexto de RLS por transação (dono: `app/plataforma/db.py`, função `transacao`)
- Variáveis: `app.usuario_id` (o `sub`), `app.organizacao_id` (UUID ou vazio) e `app.papel` (papéis reconhecidos, em
  ordem alfabética, separados por vírgula).
- São as primeiras instruções da transação: `SELECT set_config($1, $2, true)`, com parâmetro, nunca texto montado.
  O `SET LOCAL app.organizacao_id = '<uuid>'` dos exemplos do CA-3 tem o mesmo efeito.
- `transacao` recebe valores simples (`usuario_id`, `organizacao_id`, `papeis`), e não o `Principal`: `plataforma` não
  importa contexto.
- Sem contexto, a política compara com `NULL` e a consulta devolve 0 linhas.
- O `nullif` é obrigatório: numa conexão do pool que já teve `set_config` local, a variável volta como texto vazio, e
  `''::uuid` daria erro. O teste do CA-3 cobre os dois casos, conexão nova e conexão reutilizada com o pool em 1
  conexão (comportamento do Postgres citado de memória; o teste é a prova).
- Organização malformada (`nao-e-uuid`) dá erro de conversão, nunca linha (Q-CA3-1).
- Escrita: com o contexto de A, inserir linha de A funciona e inserir linha de B dá o erro de política de RLS, não
  erro de permissão (`pampa_app` tem `INSERT`; quem barra é o `WITH CHECK`).
- A política vale para toda role, sem `TO`. Com `FORCE`, o dono também obedece a ela. A carga do teste entra por
  `pampa_admin` (superusuário não passa por RLS) ou pelo dono com o contexto da organização.

Reversão: `0002` remove a política e a tabela; `0001` remove schemas e extensões. As roles ficam: são do cluster, e
outro banco do mesmo cluster (teste, floor) depende delas. O teste sobe, desce até a base e sobe de novo.

## Lições aplicáveis (vault)
- `patterns/postgres-rls-nonbypass-app-role.md` — RLS só vale com role de aplicação sem BYPASSRLS e que não é dona;
  `FORCE`, `set_config` local com parâmetro, e sem contexto o resultado é zero linha. Virou D16 e o teste do CA-3.
- `mistakes/suite-que-mocka-o-gate-de-auth-prova-zero-do-gate.md` — o `/api/me` precisa de um teste sem mock na
  fronteira: app montado, JWKS servido por HTTP local, chave RSA gerada em memória e os negativos do CA-5.
- `patterns/alembic-raw-sql-revisions-with-advisory-lock.md`, com
  `mistakes/alembic-env-py-reconfigura-logging-silencia-app.md` — Alembic com SQL explícito, `pg_advisory_xact_lock`
  no `env.py`, id de revisão com até 32 caracteres e a guarda `configure_logger`, porque o teste chama o Alembic
  dentro do processo.
- `patterns/keycloak-26-bootstrap-admin-env-vars.md` — `KC_BOOTSTRAP_ADMIN_USERNAME`, `KC_BOOTSTRAP_ADMIN_PASSWORD`
  e `KC_HOSTNAME` com a URL completa; os nomes antigos são ignorados sem erro. Conferido no guia do 26.8.
- `patterns/postgres-custom-extension-image-single-layer-compile-purge.md` — base fixada por digest e instalação num
  `RUN` só. Aqui sem compilar: o pacote do pgvector existe no repositório PGDG da imagem.

## Regras e donos
| Regra | Módulo dono | Consumidores | Teste de domínio |
|-------|-------------|--------------|------------------|
| Validação do JWT: RS256 fixo, assinatura por JWKS, `iss`, `aud`, `exp` e claims exigidas | `backend/app/identidade/token.py` | dependência `principal_atual`; toda rota protegida | `tests/identidade/test_token.py` e `tests/identidade/test_api_me.py` (JWKS por HTTP local, sem mock) |
| Papéis reconhecidos e organização do usuário, a partir das claims | `backend/app/identidade/principal.py` | `/api/me`; quem chama `transacao` | `tests/identidade/test_principal.py` |
| Contexto de RLS por transação | `backend/app/plataforma/db.py` (`transacao`) | todo acesso a tabela com RLS | `tests/plataforma/test_rls.py`, com Postgres real e a role `pampa_app` |
| Política de RLS por organização | revisão `0002_dados_sonda_rls` | `dados.sonda_rls` | o mesmo `test_rls.py`, que também confere `rolsuper`, `rolbypassrls` e o dono da tabela |
| Formato de erro da API | `backend/app/plataforma/erros.py` | handlers em `app/main.py`; `frontend/src/api/` | `tests/plataforma/test_erros.py` |
| Campos do log e o que nunca entra nele | `backend/app/plataforma/log.py` | API, worker e scheduler | `tests/plataforma/test_log.py` |
| O que é estar pronto | `backend/app/plataforma/saude.py` | `GET /health/ready` | `tests/plataforma/test_saude.py` |
| Encerramento limpo no SIGTERM | `backend/app/plataforma/processo.py` | `app/worker.py`, `app/scheduler.py` | `tests/plataforma/test_processo.py` (subprocesso, sinal, código de saída e tempo) |
| Token só em memória e PKCE S256 | `frontend/src/auth/oidc.ts` | `auth/Sessao.tsx`, `api/cliente.ts` | `src/auth/oidc.test.ts` e o E2E do CA-6 |
| Lista das abas: rótulo, rota e ordem | `frontend/src/components/abas.ts` | `SideNav`, rotas, E2E | `src/components/abas.test.ts` |
| Tokens visuais | `frontend/src/styles/tokens.css`, cópia do frontmatter do `DESIGN.md` | todo componente | `src/styles/tokens.test.ts`, que compara as cores com o `DESIGN.md` |

## Faixas
| Faixa | Executor | Pasta (Ground ou floor) | Banco/portas, se floor | Tarefas |
|-------|----------|-------------------------|------------------------|---------|
| A | Backend | Ground, `backend/` | — | R1-A1 a R1-A6 |
| B | Frontend | Ground, `frontend/` | — | R1-B1 a R1-B4 |
| C | DevOps (recrutar) | Ground: `infra/`, `scripts/`, `mocks/` e arquivos da raiz (`Makefile`, `.env.example`, `.gitignore`, configuração dos scanners) | — | R1-C1 a R1-C4 |

Regras: no máximo 3 em paralelo; carga parecida; floor só quando duas faixas mexem no mesmo app; dependência entre
faixas só pelo branch da rodada; em UI, o componente canônico sai primeiro.

- Carga estimada: A 38%, B 28%, C 34%. Sem floor: cada faixa tem a sua pasta, e nenhuma sobe servidor na pasta da
  outra.
- Primeira onda, em paralelo: R1-A1, R1-B1 e R1-C1. R1-C4 fecha a rodada, depois de A1, B1 e C1.
- Arquivo da raiz é da faixa C. A e B pedem a mudança na ENTREGA (por exemplo, linha nova no `.gitignore`).
- Na faixa B, R1-B2 é o componente canônico: QA e Revisor o conferem antes de R1-B4. R1-B3 não depende do visual e
  segue enquanto isso.

## Plano de tarefas
| ID | Tarefa | Faixa | Role | Risco | Arquivos (dono) | Depende de | CAs |
|----|--------|-------|------|-------|-----------------|------------|-----|
| R1-A1 | Scaffold do backend: `pyproject.toml` e `uv.lock`, árvore de contextos vazios, `app/plataforma/` (`config`, `log`, `erros`), `app/main.py` com `/health/live`, o lifespan (`pronto`, `encerrado`) e os handlers de erro, configuração de ruff, mypy, pytest, cobertura de ramos, import-linter, vulture e deptry, `backend/scripts/piso_cobertura.py` com os pisos (D20) e o teste que compara `config.py` com o `.env.example` | A | Backend | médio | `backend/` | — | CA-4 (live), CA-7 (API; ver Riscos, item 2), CA-8, CA-9 (log) |
| R1-A2 | Migração e RLS: Alembic, `0001_base`, `0002_dados_sonda_rls`, `plataforma/db.py` (pool e `transacao`), fixture de banco por execução, testes com o Postgres do compose | A | Backend | alto | `backend/migrations/`, `backend/alembic.ini`, `backend/app/plataforma/db.py`, `backend/tests/` (fixture e `plataforma/`) | R1-A1, R1-C1 | CA-2, CA-3 |
| R1-A3 | Identidade: `token.py`, `principal.py`, dependência `principal_atual`, `GET /api/me`, CORS | A | Backend | alto | `backend/app/identidade/`, `backend/tests/identidade/` | R1-A1 | CA-5 |
| R1-A4 | `GET /health/ready` com Postgres, RabbitMQ e Redis | A | Backend | médio | `backend/app/plataforma/saude.py` e o teste | R1-A1, R1-C1 | CA-4 |
| R1-A5 | Worker e scheduler: `plataforma/processo.py`, `app/worker.py`, `app/scheduler.py` | A | Backend | médio | os três arquivos e o teste | R1-A1, R1-C1 | CA-7 |
| R1-A6 | OpenTelemetry na API: trace, métrica por rota e log por OTLP; linha `http_requisicao` com `trace_id` e `usuario_hash` | A | Backend | médio | `backend/app/plataforma/telemetria.py`, `log.py` e os testes | R1-A3; para o ponta a ponta, R1-C3 | CA-9 |
| R1-B1 | Scaffold do front: Vite, React 19, TypeScript estrito, ESLint, Vitest com piso de ramos, knip, scripts do AGENTS.md, `tokens.css`, fontes locais e o teste de paridade com o `DESIGN.md` | B | Frontend | baixo | `frontend/` | — | CA-8 |
| R1-B2 | App shell canônico: faixa tricolor, barra superior, barra lateral com as 6 abas por teclado e foco visível, área de conteúdo, 6 páginas vazias e rotas | B | Frontend | médio | `frontend/src/components/`, `frontend/src/pages/` | R1-B1 | CA-6 (abas, teclado, foco, `lang`), visual |
| R1-B3 | Login: `auth/` (D21), rota `/callback`, guarda de sessão, nome pelo `/api/me`, logout | B | Frontend | alto | `frontend/src/auth/`, `frontend/src/api/` | R1-B1; para o ponta a ponta, R1-C2 e R1-A3 | CA-6 |
| R1-B5 | Tema do Keycloak (CA-10, pedido do Gustavo): login, erro e logout com os tokens do DESIGN.md, faixa tricolor, nome PampaSentinel, pt-BR; teste de paridade com o tokens.css; realm com loginTheme. Vem antes do B4 (o E2E usa os seletores da tela de login) | B | Frontend | alto (artefato ao usuário) | `infra/keycloak/themes/` (cedida à faixa B), linha loginTheme do realm JSON, compose (montagem do tema) | R1-B3, R1-C2-I18N | CA-10 |
| R1-B4 | E2E Playwright do CA-6: login com `code_challenge_method=S256`, 6 abas e nome, storages e cookies sem token, logout, senha errada, F5, Voltar depois do logout, callback forjado, seta e foco | B | Frontend | médio | `frontend/e2e/`, `frontend/playwright.config.ts` | R1-B2, R1-B3, R1-C2, R1-A3 | CA-6 |
| R1-C1 | Compose base: `infra/compose.yml`, `infra/compose.servicos.yml`, `infra/postgres/Dockerfile`, healthchecks, `.env.example` (D19), `scripts/env-dev.sh`, `.gitignore`, `mocks/README.md` | C | DevOps | médio | `infra/`, `scripts/env-dev.sh`, `mocks/`, arquivos da raiz | — | CA-1 |
| R1-C2 | Keycloak: realm `infra/keycloak/pampasentinel-realm.json` (D18), tempo do primeiro `up --wait` medido, e `scripts/token-dev.py`, que tira um access token real pelo fluxo code + PKCE | C | DevOps | alto | `infra/keycloak/`, `scripts/token-dev.py` | R1-C1 | CA-1 (import do realm), CA-5 (token real), CA-6 |
| R1-C3 | Profile `obs`: `infra/compose.obs.yml` e `infra/obs/` (Collector, Prometheus, Loki, Tempo e Grafana com as fontes de dados); medição de memória com e sem `obs` na ENTREGA | C | DevOps | médio | `infra/compose.obs.yml`, `infra/obs/` | R1-C1; para o ponta a ponta, R1-A6 | CA-9, requisito de recursos |
| R1-C4 | `Makefile` com `gates` (15 gates, D20), `scripts/gate.sh`, gitleaks, semgrep e trivy por imagem, com a configuração de cada um, e `scripts/gates-mordem.sh` | C | DevOps | médio | `Makefile`, `scripts/gate.sh`, `scripts/gates-mordem.sh`, `.gitleaks.toml`, `.semgrepignore`, `.trivyignore` | R1-A1, R1-B1, R1-C1 | CA-8 |

Risco: baixo (texto, estilo, refatoração) · médio (regra, tela, fluxo) · alto (auth, dado pessoal, dinheiro, migração,
contrato entre apps, artefato entregue ao usuário).

## Decisões
Numeração e registro: os de "Decisões novas" no AGENTS.md (no padrão do kit, a série D, continuando do último número do
`decisoes.md` do second brain). No fechamento, o Maestro leva a decisão, o porquê e as alternativas para esse registro, e
o contrato para o documento de contratos do projeto.

### D14 — `identidade` enxuto com fachada, e pacote transversal `app/plataforma` (2026-12-08)
- Contexto: a forma do `identidade` estava em aberto (arquitetura §17). API, worker e scheduler precisam do mesmo
  código de config, log, banco e broker, e a seção Estrutura do AGENTS.md não tem lugar para ele.
- Decisão:
  - `app/identidade/` sem camadas: `principal.py` (dataclass imutável `Principal`: `sub`, `usuario`, `nome`, `papeis`,
    `organizacao_id`), `token.py` (validação) e `api.py` (dependência `principal_atual` e a rota `/api/me`). O
    `__init__.py` é a fachada e exporta só `Principal` e `principal_atual`.
  - Sem porta: só existe um emissor de token. No teste, um servidor HTTP local entrega o JWKS de uma chave RSA gerada
    em memória.
  - A validação é síncrona (o `PyJWKClient` do PyJWT usa `urllib`): a dependência é `def`, e o FastAPI a roda no pool
    de threads. Conferido no PyJWT 2.15.1 instalado: o `urllib` em `PyJWKClient.fetch_data`,
    `decode(jwt, key, algorithms, options, audience, issuer, leeway)` e as exceções `ExpiredSignatureError`,
    `InvalidAudienceError`, `InvalidIssuerError`, `InvalidAlgorithmError`, `MissingRequiredClaimError`,
    `PyJWKClientError` e `PyJWKClientConnectionError`. Os parâmetros do `PyJWKClient` estão em Contratos.
  - `app/plataforma/`: `config.py`, `log.py`, `erros.py`, `db.py`, `saude.py`, `processo.py` e `telemetria.py`. Sem
    regra de negócio.
  - Contratos do import-linter: camadas nos três contextos hexagonais (`api`, `infrastructure`, `application`,
    `domain`, de fora para dentro); `domain` e `application` não importam `app.plataforma`, FastAPI, psycopg, aio-pika
    nem redis; os cinco contextos com schema não se importam entre si; de `identidade`, os outros importam só a
    fachada; `plataforma` não importa contexto.
- Alternativas consideradas: hexagonal completo com a porta `VerificadorDeToken` (não há segunda implementação real);
  middleware global de autenticação (a dependência por rota deixa explícito o que é protegido); config e log
  repetidos em `main.py`, `worker.py` e `scheduler.py` (três cópias).
- Consequências: a seção Estrutura do AGENTS.md ganha a linha do `plataforma/` no fechamento. A fachada entre
  contextos de negócio fica para quando existir a primeira (rodada 2); até lá a regra é "não se importam".

### D15 — Migração: Alembic com SQL explícito, árvore única, rodada à parte (2026-12-08)
- Contexto: o acesso é por `psycopg` com SQL explícito, sem ORM (arquitetura §10). A migração cria extensão, role e
  política, o que pede superusuário; a aplicação conecta sem DDL.
- Decisão:
  - Alembic 1.20.1, revisões em Python com `op.execute()` de SQL explícito. Sem autogenerate e sem modelos. O
    SQLAlchemy entra só como dependência do Alembic, com URL `postgresql+psycopg://`.
  - Uma árvore para o monólito: `backend/alembic.ini` e `backend/migrations/` (`env.py`, `versions/`). História
    linear. Arquivo e id no formato `NNNN_<contexto>_<assunto>`, com até 32 caracteres.
  - Comando de migração: `cd backend && uv run alembic upgrade head`. Conecta como `pampa_admin`, com
    `DB_ADMIN_SENHA`. Nunca roda no `lifespan`.
  - Todas as revisões pendentes rodam numa transação só (o DDL do Postgres é transacional). Migração morta no meio
    não deixa metade: rodar de novo sai com 0 e o schema fica igual ao de uma execução limpa (CA-2).
  - `env.py`: `pg_advisory_xact_lock` com chave fixa, escrita no próprio `env.py`, antes de migrar, e a guarda
    `configure_logger`. O teste do CA-2 segura essa mesma trava para fazer a migração esperar antes do SIGKILL.
  - Toda revisão tem `downgrade()` que funciona (a exceção das roles está em Modelo de dados).
  - A senha de `pampa_app` vai cifrada para o servidor (SCRAM, pela função de cifrar senha do libpq), nunca em claro
    no SQL: comando que falha vai para o log do Postgres. Conferido no psycopg 3.3.9 instalado:
    `psycopg.pq.PGconn.encrypt_password(passwd, user, algorithm=None)`.
  - Teste de integração: usa o Postgres do compose (a SPEC pede a infra no ar para esses testes). Cada execução cria
    um banco próprio, `pampasentinel_teste_<sufixo>`, migra, testa e apaga; o teste de descer até a base roda nele.
    O RabbitMQ e o Redis do teste também são os do compose.
  - Sem a infra, a sessão do pytest falha logo, com o comando do compose na mensagem. Nunca pula teste.
- Não conferido: que o Alembic junta as revisões numa transação só por padrão. O teste do SIGKILL é a prova.
- Alternativas consideradas: executor próprio de arquivos `.sql` (reescreve controle de versão e trava); dbmate
  (binário fora do `uv`); migrar no `lifespan` (a role da aplicação precisaria de DDL, e o CA-2 proíbe); uma árvore
  por contexto (várias cabeças sem ganho agora); Testcontainers (uma dependência a mais, e a SPEC já fixa a infra do
  compose para os testes de integração).
- Consequências: rodar o comando duas vezes é no-op com saída 0 (CA-2). O deptry precisa enxergar `migrations/`, para
  não acusar o Alembic como dependência sem uso. As roles são do cluster e servem a todos os bancos de teste. Trocar
  `DB_APP_SENHA` depois da primeira migração não muda a senha da role: pede `ALTER ROLE` ou volume novo.
- Lição do vault aplicada: `patterns/porta-livre-e-banco-por-execucao-em-teste-de-integracao.md`.

### D16 — Roles de banco e RLS (2026-12-08)
- Contexto: D10 pede schema por contexto com role própria e RLS. O CA-2 pede que a role da aplicação não seja dona
  das tabelas, e o CA-3, que ela não consiga desligar a política. A SPEC deixou a Q-CA2-2 para o Design.
- Decisão: o que está em Modelo de dados. Uma role dona por contexto (`NOLOGIN`), uma role de aplicação para os três
  processos (`pampa_app`), a tabela-sonda em `dados`, `ENABLE` mais `FORCE` na tabela, política para toda role e
  contexto por `set_config` local. Fecha a Q-CA2-2.
- Alternativas consideradas: uma role de login por contexto, com cinco pools (custo sem uso nesta rodada);
  `SET LOCAL ROLE <contexto>_app` por transação (isola contexto no banco, mas ninguém precisa disso ainda; se a
  rodada 2 pedir, entra em `transacao`, num lugar só); aplicação como dona com `FORCE` (o dono pode desligar a
  política, e o CA-3 falha); política só `TO pampa_app` (o dono ficaria sem política e não conseguiria inserir a
  carga do teste, que o exemplo do CA-3 atribui a ele).
- Consequências: entre contextos, o isolamento em tempo de execução é do import-linter, não do banco. `pampa_app` não
  desliga a política: `ALTER TABLE` e `DROP POLICY` exigem o dono, e com `row_security = off` a consulta dá erro em
  vez de devolver tudo (conhecimento geral do Postgres; o teste do CA-3 prova os três).

### D17 — Imagem do Postgres: `postgis/postgis:18-3.7` mais pgvector por pacote (2026-12-08)
- Contexto: a SPEC deixou para o Design a escolha entre imagem pronta e Dockerfile próprio. Não há imagem oficial com
  as duas extensões.
- Decisão:
  - `infra/postgres/Dockerfile`, com a base por digest (tabela de versões) e um `RUN` só:
    `apt-get install --no-install-recommends postgresql-18-pgvector`, limpeza das listas do apt e remoção de
    `/docker-entrypoint-initdb.d/10_postgis.sh`. Imagem `pampasentinel/postgres:18-3.7-pgvector`, construída pelo
    compose.
  - Conferido dentro da imagem: Debian trixie, Postgres 18.7, PostGIS 3.7.0, candidato `postgresql-18-pgvector` 0.8.7
    (um pacote, sem dependência nova), `pg_isready` presente e `PGDATA=/var/lib/postgresql/18/docker`.
  - Volume montado em `/var/lib/postgresql`, e não em `/var/lib/postgresql/data` (consequência do `PGDATA` acima).
  - O script de init sai porque cria extensões só no banco inicial (e ainda topology e tiger). Com ele, o banco
    principal ficaria diferente do banco de teste e do banco de floor. A migração é a única fonte.
  - Healthcheck: `pg_isready` com usuário e banco.
- Alternativas consideradas: `pgvector/pgvector:0.8.7-pg18-trixie` mais PostGIS por pacote (88 pacotes a instalar,
  contados com o apt dentro da imagem `pgvector/pgvector:pg18`); `postgres:18` mais os dois pacotes (mesmo custo, sem
  ganho); imagem de terceiro com as duas extensões (origem sem garantia); compilar o pgvector (desnecessário, o
  pacote existe).
- Consequências: a base só tem amd64 (API do Docker Hub). Serve à máquina de dev; em arm64 a troca é para a segunda
  alternativa. A versão do pacote do apt não fica fixa, porque o PGDG retira versões antigas; o teste lê `extversion`
  e a ENTREGA registra o número.

### D18 — Keycloak: versão, realm, client, audience, papel, organização e usuário de dev (2026-12-08)
- Contexto: D7. O realm é versionado e importado no boot, e o usuário de dev nasce do `.env`, sem senha no repo. A
  SPEC deixou a Q-CA5-2 (qual `aud` a API exige) para o Design.
- Decisão:
  - Serviço: `start-dev --import-realm`, banco H2 interno, sem volume. `KC_BOOTSTRAP_ADMIN_USERNAME` e
    `KC_BOOTSTRAP_ADMIN_PASSWORD` vindos do `.env`, `KC_HOSTNAME=http://localhost:8190` e `KC_HEALTH_ENABLED=true`.
    Porta `127.0.0.1:8190:8080`; a 9000, de gerência, não é publicada.
  - Healthcheck: o comando com `/dev/tcp` do guia de health, em `/health/ready` na porta 9000 (a imagem não tem
    curl), com `start_period` de 90 s. O primeiro `up --wait`, com o import, tem de caber nos 180 s do CA-1
    (Q-CA1-1): o executor mede e registra.
  - Senha de admin vazia ou ausente no `.env`: o `up` para antes de criar container, pela regra `${VAR:?}` de D19.
  - Realm `pampasentinel`, no arquivo `infra/keycloak/pampasentinel-realm.json`, montado em
    `/opt/keycloak/data/import/`.
  - Client `pampasentinel-web`: público, só o fluxo padrão (sem implícito e sem grant de senha), PKCE S256
    obrigatório, redirect `http://localhost:5173/callback` (exato, sem curinga), web origin `http://localhost:5173` e
    retorno do logout `http://localhost:5173/`.
  - Audience (fecha a Q-CA5-2): mapper de audience fixa no client `pampasentinel-web`, com o valor
    `pampasentinel-api`. A API confere que `aud` contém esse valor. Não existe client para a API. Token de outro
    client não leva essa audience e é recusado.
  - Papel de realm `operador`. A API ignora os papéis padrão do Keycloak em `realm_access.roles`.
  - Organização: atributo de usuário `organizacao_id`, declarado no perfil de usuário do realm com edição só pelo
    admin, e um mapper de atributo que o põe no access token como a claim `organizacao_id`.
  - Usuário de dev no próprio JSON: `username` `${KEYCLOAK_DEV_USUARIO}`, senha `${KEYCLOAK_DEV_SENHA}` não
    temporária, nome, sobrenome e e-mail preenchidos (`operador.dev@example.org`, verificado), papel `operador` e
    `organizacao_id` `00000000-0000-4000-8000-000000000001`. O compose passa as duas variáveis ao container.
  - Como escrever o JSON: configure num Keycloak em execução (console ou `kcadm.sh`), exporte e enxugue. O export é
    a fonte dos nomes de campo, e não a memória.
  - `scripts/token-dev.py`, só com a biblioteca padrão do Python: faz o fluxo code + PKCE com o usuário do `.env` e
    imprime só o access token. É assim que o QA e a Segurança tiram o token real do CA-5, sem abrir o grant de senha
    no client.
  - O mesmo script aceita `--client` e `--redirect-uri`. Com `account-console`, client que o Keycloak cria em todo
    realm (de memória; o executor confirma no export), sai o token "de outro client, sem o mapper" do CA-5.
- Fontes, guias do 26.8 lidos em 2026-12-08: `server/importExport` (`--import-realm`, pasta de import, `${VAR}` em
  qualquer configuração do realm, import pulado se o realm já existe); `server/containers`
  (`KC_BOOTSTRAP_ADMIN_*`, `start-dev --import-realm`); `server/hostname` (URL completa); `observability/health`
  (porta 9000, `/health/ready`, comando sem curl); guia de administração (PKCE por client, audience fixa com valor
  livre, atributo não declarado é ignorado por padrão, retorno do logout).
- Não executado nesta sessão: o import com `${VAR}` dentro de `credentials`, e os nomes dos campos no JSON (método do
  PKCE, tipo do mapper de audience e os outros). Se o `${VAR}` na senha não funcionar, o caminho é um serviço de uma
  execução no compose que cria o usuário com `kcadm.sh`; isso volta para mim como mudança de contrato.
- Alternativas consideradas: Keycloak sobre o Postgres do projeto (mais estado para manter em dev; o realm já é
  reproduzível pelo JSON); client separado para a API (só se justifica com papéis de client); organização por grupo
  ou pelo recurso Organizations do Keycloak (mais peças do que um atributo); client de teste com grant de senha (abre,
  no realm versionado, um fluxo que a SPEC não quer); `keycloak-config-cli` (ferramenta a mais).
- Consequências: sem volume, mudar o JSON pede recriar o container (`up -d --force-recreate keycloak`), e as sessões
  caem a cada recriação. Usuário importado sem nome ou e-mail cai na tela de completar perfil no primeiro login e
  trava o E2E (conhecimento geral; por isso os campos vão preenchidos).

### D19 — `.env` único na raiz, lido pelo compose por `include`; variáveis novas (2026-12-08)
- Contexto: o `.env` fica na raiz e o compose, em `infra/`. O comando do CA-1 leva `--env-file .env`; os outros
  comandos da SPEC (`ps`, `stop`, `pause`, `port`) não levam. Medido com o Compose v5.7.1 desta máquina: com
  `-f infra/compose.yml` e sem mais nada, o `.env` da raiz não é lido (só o de `infra/`), e o nome padrão do projeto
  vira `infra`.
- Decisão:
  - `infra/compose.yml` tem só `name: pampasentinel` e o `include`, com `env_file: ../.env`, de
    `compose.servicos.yml` e `compose.obs.yml`. Medido: a interpolação lê o `.env` da raiz com e sem `--env-file`, a
    partir de qualquer pasta; o `--profile obs` atravessa o `include`; sem `.env`, o comando falha dizendo o arquivo
    que falta.
  - Segredo entra no container só por `environment:`, com `${VAR:?mensagem}`. Medido: variável ausente ou vazia faz
    o compose sair com 1 e a mensagem com o nome da variável (adversarial do CA-1).
  - Nunca `env_file:` no serviço: ele levaria o `.env` inteiro, com a `LLM_API_KEY`, para container de terceiro.
  - Backend: o `pydantic-settings` lê o `.env` da raiz por caminho calculado a partir do arquivo. Host, porta,
    usuário e senha seguem separados até o driver; nenhuma URL com senha é montada nem logada.
  - Front: `envDir: '..'` no `vite.config.ts`; só `VITE_*` chega ao bundle, e nenhum segredo leva esse prefixo. Não
    criar `frontend/.env.*`: o `.gitignore` os esconde e o gate de commit para a rodada.
  - `scripts/env-dev.sh` acrescenta ao `.env` local as senhas que faltam, com valor aleatório. Não imprime valor e
    não toca em linha existente. Sem ele a rodada autônoma pararia à espera de alguém preencher senha.
  - Variáveis novas no `.env.example`, na tabela abaixo: senha vazia, o resto com o valor de dev.

| Variável | Valor no `.env.example` | Quem lê |
|----------|-------------------------|---------|
| `DB_HOST`, `DB_PORTA`, `DB_NOME` | `localhost`, `5442`, `pampasentinel` | backend, compose |
| `DB_ADMIN_SENHA` | vazio | compose (senha de `pampa_admin`), migração |
| `DB_APP_SENHA` | vazio | migração (cria `pampa_app`), backend |
| `RABBITMQ_HOST`, `RABBITMQ_PORTA`, `RABBITMQ_VHOST`, `RABBITMQ_USUARIO` | `localhost`, `5682`, `/`, `pampa` | backend, compose |
| `RABBITMQ_SENHA` | vazio | backend, compose |
| `REDIS_HOST`, `REDIS_PORTA`, `REDIS_PREFIXO` | `localhost`, `6390`, `pampa:` | backend |
| `REDIS_SENHA` | vazio | backend, compose |
| `KEYCLOAK_ADMIN_USUARIO`, `KEYCLOAK_ADMIN_SENHA` | `admin`, vazio | compose |
| `KEYCLOAK_DEV_USUARIO`, `KEYCLOAK_DEV_SENHA` | `operador.dev`, vazio | compose (import do realm), E2E, `token-dev.py` |
| `OIDC_ISSUER` | `http://localhost:8190/realms/pampasentinel` | backend |
| `OIDC_AUDIENCE` | `pampasentinel-api` | backend |
| `OIDC_JWKS_URL` | `http://localhost:8190/realms/pampasentinel/protocol/openid-connect/certs` | backend |
| `CORS_ORIGENS` | `http://localhost:5173` | backend |
| `LOG_NIVEL` | `INFO` | backend |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | vazio; com `obs`, `http://localhost:4348` | backend |
| `GRAFANA_ADMIN_SENHA` | vazio | compose (`obs`) |
| `VITE_OIDC_AUTHORITY` | `http://localhost:8190/realms/pampasentinel` | front |
| `VITE_OIDC_CLIENT_ID` | `pampasentinel-web` | front |
| `VITE_API_URL` | `http://localhost:8040` | front |

- Não conferido: o caminho do JWKS em `OIDC_JWKS_URL` está citado de memória. O executor confere no `jwks_uri` do
  `.well-known/openid-configuration` do Keycloak em execução.
- Alternativas consideradas: `.env` em `infra/` (dois arquivos de segredo); link simbólico `infra/.env` (passo a mais
  no clone limpo); depender só do `--env-file` (os comandos da SPEC sem a flag falhariam na interpolação); URL
  completa com senha por serviço (a senha ficaria em dois lugares, e a URL acaba em log).
- Consequências: nomes de role e de usuário fixos (`pampa_admin`, `pampa_app`) não viram variável. `DB_NOME`,
  `RABBITMQ_VHOST` e `REDIS_PREFIXO` são o que um floor troca. As variáveis `LLM_*` não mudam. O exemplo do CA-7 usa
  `$RABBITMQ_USER` e `$RABBITMQ_PASS` como variáveis de shell; no `.env` elas são `RABBITMQ_USUARIO` e
  `RABBITMQ_SENHA`.

### D20 — Comando único de gates: `make gates`, com 15 gates (2026-12-08)
- Contexto: a SPEC pede um comando que rode os 14 gates do escopo mais o `pnpm build`, sem parar no primeiro que
  falha, e que nunca pule gate. O `make` 4.3 está na máquina; `just` e `task` não. gitleaks, semgrep e trivy não
  estão instalados.
- Decisão:
  - `Makefile` na raiz. `make gates` roda os 15 alvos `gate-<nome>` com `-k`, imprime uma linha por gate
    (`[gate] <nome>: OK` ou `FALHOU`, por `scripts/gate.sh`) e sai diferente de 0 se algum falhou.

| Gate | Backend | Front ou repositório |
|------|---------|----------------------|
| `lint` | `ruff check .` | `pnpm lint` |
| `format` | `ruff format --check .` | — |
| `typecheck` | `mypy app` | `pnpm typecheck` |
| `testes` | `pytest`, com a infra do compose no ar | `pnpm test` |
| `cobertura` | piso de ramos por pacote | piso de ramos por pasta |
| `import-linter` | `lint-imports` | — |
| `vulture` | `vulture` | — |
| `deptry` | `deptry` | — |
| `knip` | — | `pnpm knip` |
| `pip-audit` | `pip-audit` | — |
| `pnpm-audit` | — | `pnpm audit` |
| `semgrep` | — | imagem Docker, no repositório |
| `gitleaks` | — | imagem Docker, no repositório |
| `trivy` | — | imagem Docker, no repositório e na imagem do Postgres |
| `build` | — | `pnpm build` |

  - `testes`: os de integração pedem a infra no ar. Sem ela, o gate falha dizendo o comando do compose (D15).
  - `cobertura`, backend: a tabela `[tool.pampasentinel.cobertura]` do `pyproject.toml` tem um piso para cada pacote
    de `app/`, conferido por `backend/scripts/piso_cobertura.py` sobre o relatório do coverage. Pisos: 90 em
    `identidade` e `plataforma`; 80 em `ingestao`, `dados`, `alertas`, `conhecimento` e `assistente` (Q-CA8-1).
  - Pacote sem linha executável passa, com a linha `sem linhas executáveis` na saída, e não falha por falta de dado.
    Pacote abaixo do piso derruba o gate, com o nome do pacote na mensagem.
  - `cobertura`, front: piso de 80 por pasta, em `src/auth` e `src/components`, no `vitest.config.ts`.
  - Scanners só por imagem Docker, nas versões da tabela. Sem Docker, o gate falha dizendo o que falta; nunca sai
    com 0 sem ter rodado. Binário local não é usado: a versão dele não é a fixada.
  - gitleaks: sempre com `--redact`. Cobre o histórico e os arquivos da árvore que o git não ignora (rastreados e
    novos). Arquivo ignorado, como o `.env` real, não é lido.
  - semgrep: pacotes de regra nomeados e `--metrics=off`. Sem `--config auto`, que envia dados do projeto.
  - trivy: `fs` no repo (vulnerabilidade e configuração) e `image` na imagem do Postgres construída aqui, com
    `--ignore-unfixed` e severidade HIGH e CRITICAL. Imagem de terceiro (Keycloak, RabbitMQ e as outras) não tem gate.
  - Exceção de scanner: uma linha no arquivo da ferramenta, com o id do achado, o motivo e a data, citada na ENTREGA
    para a Segurança rever. Regra inteira não se desliga.
  - `scripts/gates-mordem.sh` prova o CA-8 numa cópia (`git worktree` em pasta temporária), com três mordidas. Um
    import de `infrastructure` num módulo de `app/ingestao/domain/` derruba o `lint-imports`. Uma chave falsa no
    formato da AWS, montada em tempo de execução e nunca escrita no repo, derruba o gitleaks. Ramos sem teste num
    contexto derrubam a `cobertura`, com o nome do pacote.
  - No fim, o script remove a cópia e confere que o `git status --porcelain` está igual ao de antes.
  - O E2E não entra em `make gates`. Roda por `cd frontend && pnpm e2e`.
- Não conferido: flags e subcomandos de gitleaks, semgrep e trivy, e a chave de piso por pasta do Vitest. O executor
  lê o `--help` da imagem e o pacote instalado.
- Alternativas consideradas: `scripts/gates.sh` (perde o alvo por gate); `just` (não instalado); tarefa do `uv` ou do
  `pnpm` (cobre só um lado); binário local com a imagem como reserva (duas versões da mesma ferramenta).
- Consequências: os gates precisam de rede (pip-audit, pnpm audit, regras do semgrep, base do trivy), de Docker e da
  infra do compose no ar.

### D21 — Front: `oidc-client-ts` com `react-oidc-context`, token só em memória (2026-12-08)
- Contexto: o CA-6 e os requisitos de segurança pedem code + PKCE S256, token só em memória e logout que encerra a
  sessão no Keycloak.
- Decisão (dono: `frontend/src/auth/oidc.ts`):
  - `userStore: new WebStorageStateStore({ store: new InMemoryWebStorage() })`. O padrão da biblioteca é
    `sessionStorage`, e com ele o CA-6 falha.
  - `stateStore: new WebStorageStateStore({ store: window.sessionStorage })`. O padrão é `localStorage`. Esse registro
    guarda só o `state` e o verificador do PKCE durante o redirecionamento, some na volta e nunca contém token.
  - `redirect_uri` `http://localhost:5173/callback` e `post_logout_redirect_uri` `http://localhost:5173/`.
  - `response_type` `code` e PKCE S256 são o padrão; não usar `disablePKCE`. `scope` `openid profile`.
  - Renovação pelo refresh token, em memória (`automaticSilentRenew`, ligado por padrão).
  - Recarregar a página perde o token: o app chama `signinRedirect()`, com o caminho atual no `state`, e o cookie de
    sessão do Keycloak devolve o usuário à mesma aba sem pedir senha (Q-CA6-2).
  - Callback que falha (`state` desconhecido ou erro do Keycloak): nenhuma sessão; o app chama `signinRedirect()` de
    novo. Não há tela de erro própria nesta rodada.
  - Logout: `signoutRedirect()`. Encerra a sessão do Keycloak (Q-CA6-4) e tira o usuário da memória antes de
    navegar. Na volta, sem sessão, o app leva à tela de login do Keycloak.
  - Conferido nos `.d.ts` do `oidc-client-ts` 3.5.0 e do `react-oidc-context` 3.3.1: as duas classes, os dois
    padrões, `disablePKCE` falso por padrão, `AuthProvider`, `useAuth` e `hasAuthParams`.
- Não conferido: que o `signoutRedirect()` remove o usuário da memória antes de navegar. O caso "Voltar depois do
  logout" do E2E é a prova; se falhar, o app remove o usuário antes de chamar.
- Alternativas consideradas: `keycloak-js` 26.2.5 (também guarda em memória, mas prende o front ao Keycloak); PKCE
  escrito à mão; callback na raiz `/` (mistura a rota de entrada com a de resposta do login).
- Consequências: app e Keycloak dividem o domínio de cookie `localhost`, porque cookie não separa porta. Pela
  Q-CA6-3, fechada na SPEC, cookie com caminho começando em `/realms/` é do Keycloak e não conta; o E2E confere os
  outros. O modo estrito do React roda efeitos duas vezes em dev; o E2E cobre a volta do login nesse modo. Falha
  persistente no callback (configuração errada) vira ida e volta entre app e Keycloak; aceito em dev.

### D22 — Observabilidade: OTLP por HTTP até o Collector, e portas do profile `obs` (2026-12-08)
- Contexto: D8 e o CA-9. A API roda no host, fora do compose: o stdout dela não é log de container, e um coletor de
  log de container não a alcança.
- Decisão:
  - A API manda trace, métrica e log por OTLP sobre HTTP para o Collector. A exportação liga quando
    `OTEL_EXPORTER_OTLP_ENDPOINT` tem valor. Vazio, nada é exportado e o `trace_id` continua no log.
  - Rota na métrica: a instrumentação do FastAPI, com o modelo da rota (`/api/me`) como atributo. Requisição que
    não casa com rota (404) não pode levar o caminho cru a nenhum rótulo do Prometheus (Q-CA9-1).
  - Prazo de 60 s do CA-9 (Q-CA9-2): a API exporta métrica a cada 10 s e o Prometheus raspa a cada 5 s. Os padrões
    (60 s e 1 min, de memória) estouram o prazo.
  - Collector: recebe OTLP por HTTP; trace para o Tempo; métrica num endpoint que o Prometheus raspa; log para a
    entrada OTLP do Loki.
  - Portas no host, só em `127.0.0.1`: Collector 4348, Prometheus 9140, Loki 3140, Tempo 3240 e Grafana 3040. Ficam
    fora das portas padrão, que outros projetos da máquina usam, e estavam livres em 2026-12-08 (`ss -ltn`).
  - Grafana com as três fontes de dados provisionadas e a senha de admin do `.env`. Sem dashboard, que está fora do
    escopo.
  - Worker e scheduler: log em JSON, sem OpenTelemetry nesta rodada (a SPEC pede só na API).
  - Prova do CA-9, por script: consulta à API do Prometheus pela métrica com a rota; `query_range` no Loki pelo
    serviço `pampasentinel-api`; o `trace_id` dessa linha em `GET /api/traces/<trace_id>` do Tempo.
  - Ponte do log: o structlog escreve pelo `logging` da biblioteca padrão, com dois handlers na raiz. Um grava o
    JSON no stdout, sempre. O outro, `LoggingHandler`, manda para o OpenTelemetry, só com a exportação ligada. A
    linha que chega ao Loki é o mesmo JSON do stdout.
  - Conferido nos pacotes instalados (SDK 1.46.1, instrumentação 0.67b1): `LoggerProvider` em
    `opentelemetry.sdk.logs`; `BatchLogRecordProcessor` em `opentelemetry.sdk.logs.export`; `OTLPLogExporter` em
    `opentelemetry.exporter.otlp.proto.http._log_exporter`; os módulos dos exportadores de trace e de métrica.
    O módulo `opentelemetry.sdk._logs` está obsoleto desde a 1.46.0, e o SDK não tem mais `LoggingHandler`: ele
    está em `opentelemetry.instrumentation.logging.handler`, do pacote `opentelemetry-instrumentation-logging`.
- Não conferido: as chaves de configuração do Collector, do Loki, do Tempo e do Prometheus; o nome da métrica e do
  rótulo de rota no Prometheus; o caminho da entrada OTLP do Loki; o parâmetro do intervalo de exportação de
  métrica; se o `LoggingHandler` usa o formatador do handler no corpo do registro; que atributos a instrumentação
  põe na métrica de uma requisição sem rota. O executor cita a página ou o pacote de cada um, e o caso do 404 do
  CA-9 entra como teste.
- Alternativas consideradas: a API expõe `/metrics` e o Prometheus raspa o host (dois caminhos de telemetria, e o
  container precisa alcançar o host); Promtail ou Alloy lendo arquivo de log (a API teria de gravar arquivo, e o
  comando do AGENTS.md não faz isso); rodar a API em container no profile `obs` (muda o comando de dev).
- Consequências: com `obs` desligado, não há dependência nova no caminho da requisição. Memória da pilha: medir com
  `docker stats`, com e sem `obs` (R1-C3). Em 2026-12-08, `free -g` mostrou 18 GB disponíveis.

### D23 — Formato de erro da API e corpo do health (2026-12-08)
- Contexto: a primeira rota protegida fixa o formato de erro que o front e as próximas rodadas vão ler.
- Decisão: o envelope `codigo`, `mensagem` e `trace_id` da seção Contratos, aplicado em `app/main.py` por handlers de
  `HTTPException` e de exceção não tratada. `codigo` é estável e é o que o front lê; `mensagem` é para gente. O 401
  não diz o motivo, e a rota protegida nunca responde 5xx por causa do token. `/health/*` tem corpo próprio, porque
  quem lê é sonda.
- Alternativas consideradas: `{"detail": ...}`, o padrão do FastAPI (sem código estável e sem `trace_id`); RFC 9457,
  `application/problem+json` (cinco campos e tipo de mídia próprio, sem consumidor que peça); 503 no `/api/me`
  quando o JWKS está fora (a Q-CA5-1 decidiu 401).
- Consequências: o 422 de validação entra no mesmo envelope na primeira rota com entrada (rodada 2). Na partida a
  frio com o Keycloak fora, token válido recebe 401 até o JWKS responder; o motivo `jwks_indisponivel` fica no log.

### D24 — JWKS com cache próprio por kid, stale-if-error e freio de busca (2026-12-08, Maestro)
- Contexto: SEG-R1-A3-1 (chave retirada do JWKS continua aceita) e SEG-R1-A3-2 (Keycloak lento: cada kid novo vira
  busca de 3 s em fila) no PyJWKClient(cache_keys=True) da D14.
- Decisão: cache próprio por kid, trocado inteiro a cada busca boa do JWKS (chave retirada deixa de valer); na falha
  da busca, mantém o último conjunto (stale-if-error, preserva Q-CA5-1: Keycloak fora + JWKS em cache → 200);
  cooldown contado da tentativa, não só do sucesso; lock sem espera (quem chega durante uma busca não enfileira: kid
  desconhecido → 401 na hora). Sem mudança de contrato HTTP.
- Alternativas: manter o PyJWKClient com cache_keys (rejeitada: SEG-1 e SEG-2); TTL fixo nas chaves sem stale-if-error
  (rejeitada: quebra Q-CA5-1).
- Consequências: substitui o uso de PyJWKClient(cache_keys=True) da D14; dono: app/identidade/token.py.

### D25 — Isenção temporária da quarentena do pnpm (2026-12-08, Maestro)
- Contexto: o pnpm 11 recusa pacote publicado há menos de 24 h; typescript-eslint 8.75.0 (fixado em §Versões) saiu
  em 2026-12-07T17:06Z, e o R1-B1 gravou 11 isenções em minimumReleaseAgeExclude (SEG-R1-B3-3, 🔵).
- Decisão: a isenção vale até 2026-12-08T17:06Z (14:06 em Brasília). O primeiro cartão do Frontend depois disso
  apaga as 11 linhas e reinstala; se a rodada fechar antes, vira o primeiro item da rodada 2.
- Alternativas: fixar a versão anterior do typescript-eslint (rejeitada: não aceita TypeScript 7, medido no Design);
  manter a isenção sem prazo (rejeitada: desliga a quarentena para esses pacotes de vez).

### D26 — Quarentena do uv e regras do semgrep versionadas (2026-12-08, Maestro)
- Contexto: SEG-R1-C4-2 (🟡): o semgrep baixa as regras ao vivo (veredito muda sem o repo mudar) e acusa
  `[tool.uv]` sem cooldown; `exclude-newer = "7 days"` sozinho recusa o fastapi 0.165.2 fixado (medido no R1-C4).
- Decisão: (a) backend: `exclude-newer = "7 days"` em `[tool.uv]` com isenção só dos pacotes fixados mais novos que
  isso (`exclude-newer-package`, se o uv 0.11 tiver, com contrato citado), com prazo como na D25; se o uv não
  suportar, `# nosemgrep` com data de revisão. (b) gate: os pacotes de regra do semgrep ficam num arquivo datado no
  repo, usado por `--config <arquivo>`, atualizado de propósito.
- Alternativas: só nosemgrep (rejeitada como primeira opção: o front já tem quarentena, D25); regras ao vivo
  (rejeitada: SEG-R1-C4-2).

### D27 — Falha no callback do login não gera laço (2026-12-08, Maestro; muda a D21)
- Contexto: R1-B6 mediu 77 idas ao /auth e 77 ao /token em 8 s quando só o /token falha (laço de login); a D21
  aceitava isso em dev. Com a força bruta ligada (R1-C-POL), o laço ainda pode travar a conta.
- Decisão: callback que falha por rede, timeout ou 5xx mostra a tela de erro da P-5 (sem novo login automático); só
  state desconhecido ou ausente começa login novo, no máximo uma vez por carga de página; a busca dos metadados OIDC
  tem tempo limite (o valor vai na ENTREGA) e, estourado, mostra a mesma tela.
- Alternativas: manter (rejeitada: laço contra o Keycloak e risco de travar a conta); backoff exponencial com novas
  tentativas automáticas (rejeitada: esconde a falha do operador).

### D28 — JWKS: com o cache vazio, a requisição espera a busca em andamento (2026-12-09, Maestro; muda a D24)
- Contexto: R1-A-POL1 mediu, com a API recém-subida, 8 requisições válidas juntas → 1x200 e 7x401; se a primeira busca
  falha, 30 s de 401 mesmo com o Keycloak de volta.
- Decisão: com o cache vazio, quem chega durante uma busca espera por ela (até o tempo limite da busca) e usa o
  resultado; com o cache cheio e kid desconhecido, segue a D24 (401 na hora, sem fila). Com o cache vazio, o freio
  depois de uma busca que falhou cai para 5 s (uma busca por vez continua valendo).
- Alternativas: manter a D24 (rejeitada: 401 para usuário válido na partida); fila em todo caso (rejeitada: a D24 tirou
  a fila por causa do SEG-R1-A3-2).

## Riscos e pontos de decisão
Lacunas da SPEC achadas por medição. Decididas pelo Maestro no Gate 2 (2026-12-08), pela proposta do item 1 e pela
opção (a) do item 2; o texto está na SPEC, em "Ajustes do Gate 1", na linha do Gate 2:
1. CA-9, "toda linha de log da API é JSON". Com o comando do AGENTS.md (`--reload`), 4 linhas do supervisor do
   uvicorn saem em texto (medido, uvicorn 0.56.0). Proposta: o CA-9 mede com o comando sem `--reload`, o mesmo do
   teste de SIGTERM do CA-7. O uvicorn lê `UVICORN_*` do ambiente (medido com `UVICORN_PORT`), mas o comando do
   AGENTS.md não exporta nada.
2. CA-7 e Q-CA7-1, "SIGTERM encerra a API com código 0". Medido: `uv run uvicorn app.main:app --port <porta>` faz o
   shutdown limpo em 0,2 s e sai com 143, porque o uvicorn 0.56.0 reenvia o SIGTERM a si mesmo no fim. Worker e
   scheduler saem com 0 (medido com processo de teste pelo `uv run`). Opções:
   - (a) recomendada: para a API, o CA aceita 143 quando o log tem `encerrado` e a porta 8040 fica livre em 10 s;
   - (b) lançador próprio, `uv run python -m app.api`, que controla o sinal e sai com 0, e muda o comando do
     AGENTS.md;
   - (c) truque de sinal no import do app: depende de detalhe interno do uvicorn; não recomendo.

Riscos, com a guarda de cada um:
3. Realm: o import de `${VAR}` na senha não foi executado (D18). Guarda: o E2E do CA-6 e o `token-dev.py` falham se
   o usuário não nascer.
4. Gate que depende de fora: a base de vulnerabilidade muda sem o repo mudar, e uma CVE na imagem base pode travar a
   rodada autônoma. Guarda: `--ignore-unfixed` e exceção com id, motivo e data, revista pela Segurança (D20).
5. RLS inerte sem ninguém notar. Guarda: `test_rls.py` conecta como `pampa_app` e confere `rolsuper`, `rolbypassrls`
   e o dono da tabela, além das linhas.
6. Suíte de auth que não testa o gate. Guarda: `test_api_me.py` sem mock na fronteira (Lições, segundo item).
7. Variável nova sem entrada no `.env.example` derruba o boot em outro ambiente
   (`mistakes/secret-fail-fast-exige-todos-ambientes.md`). Guarda: o teste de R1-A1 que compara os campos de
   `config.py` com as chaves do `.env.example`.
8. Tokens visuais divergirem do `DESIGN.md`. Guarda: `tokens.test.ts` (R1-B1).
9. `.env` real: o gitleaks não lê arquivo ignorado e sempre roda com `--redact` (D20); o `env-dev.sh` não imprime
   valor (D19).

Para o fechamento:
10. Documentação: a linha do `plataforma/` na Estrutura do AGENTS.md; o comando do compose com `--env-file` e o
    comando de migração em Comandos; os contratos desta nota em `docs/contratos.md`; o item "forma do `identidade`"
    da arquitetura §17.
11. Recrutamento: a faixa C pede um DevOps.

Decisão do Gustavo: nenhuma pendente. Ação humana: nenhuma.
