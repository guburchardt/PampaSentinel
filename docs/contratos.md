# Contratos — PampaSentinel

Contratos de API e de eventos. A decisão de cada item está na série D (`decisoes.md` do second brain); o texto de origem de cada rodada fica em `docs/specs/<dia>-<feature>-decisoes.md`.

> Rodada 1 (Fundação, 2026-12-10): D23 (erro e health), D14 e D18 (identidade). A validação do JWKS abaixo foi trocada pelo cache próprio da **D24**, mudada pela **D28** (freio de 5 s; com o cache vazio, a requisição espera a busca em andamento). Onde o texto citar `PyJWKClient`, vale a D24/D28.


## API (base `http://localhost:8040`)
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

## Log (uma linha JSON por evento, no stdout; dono: `app/plataforma/log.py`)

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

## Processos (CA-7)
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

## Front (SPA em `http://localhost:5173`)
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

## Infra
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

## Versões dos recursos externos (conferidas em 2026-12-08)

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

