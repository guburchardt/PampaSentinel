# Arquitetura do PampaSentinel

Documento de referência para quem chega sem contexto. Registra o que foi decidido em 2026-12-08 e por quê. Não é a
SPEC: a SPEC de cada rodada sai de `docs/roadmap.md`. Em caso de conflito, vale a precedência do `AGENTS.md`.

Rótulos usados aqui:
- **não verificado**: afirmação que ninguém conferiu em documentação ou em execução.
- **estimativa**: número sem medição.
- **conhecimento geral**: fato sobre ferramenta (RabbitMQ, Keycloak, pgvector, RLS) não conferido em documentação na
  sessão de 2026-12-08. Cada contrato passa pela skill `contrato-externo` antes de virar código.

## 1. O que o sistema é

Protótipo de inteligência de risco de desastres para a defesa civil do RS. Cruza dados meteorológicos, hidrológicos,
demográficos e de ocorrências e entrega quatro coisas: login, painel de consulta com filtros, painel de alertas que se
atualiza a cada intervalo configurável, e um chat por aba cuja resposta é interface gerada (OpenUI).

O produto final é para instalação on-premises com LLM privado. O protótipo relaxa dois pontos por decisão do Gustavo
(seção 16): usa LLM hospedado e LangSmith Cloud. A arquitetura mantém os dois atrás de porta ou de configuração para a
troca não tocar na regra de negócio.

## 2. Visão geral

```
Navegador (React 19 + OpenUI) ──OIDC + PKCE──► Keycloak
      │ REST + stream (JWT)
      ▼
  API FastAPI ───────────────► Postgres (PostGIS, pgvector, RLS)
  (consultas, chat, throttling)      ▲
      ├─► Redis (cache, contadores)  │
      ├─► LLM (endpoint por env)     │
      ▼                              │
  RabbitMQ ◄── outbox ── Worker (normaliza, avalia alertas, indexa RAG)
      ▲
  Scheduler ─► Conectores (porta FonteDeDados: adaptador real | mock)
               timeout + bulkhead + breaker + rate limit por fonte

Tudo emite OpenTelemetry ─► Collector ─► Prometheus | Loki | Tempo ─► Grafana
Agente emite trace ─► LangSmith Cloud (só no protótipo)
```

Estilo: monólito modular, hexagonal por contexto, orientado a eventos. Uma base de código e três processos: API,
worker e scheduler.

## 3. Por que monólito modular

- **O domínio não está fechado.** Os requisitos dependem de meteorologistas, hidrólogos e geólogos, que ainda não foram
  ouvidos. Mover responsabilidade entre módulos do mesmo processo é refactor; entre serviços é mudança de contrato,
  migração e deploy coordenado.
- **A operação é do cliente.** Cada serviço a mais é mais um item para a TI do órgão instalar e monitorar.
- **Transação local.** Gravar o dado e o evento na mesma transação (outbox) só é simples com um banco.
- **A escala não pede.** Volume esperado: milhares de mensagens por hora (estimativa: centenas de estações, leitura a
  cada 10 a 60 min). O que escala diferente já está separado em processos.
- **Equipe pequena.** Microsserviço resolve o problema de muitas equipes no mesmo código, que aqui não existe.

O "modular" é verificado: cada contexto tem schema e role de banco próprios e só fala com os outros por evento ou pela
fachada pública. O `import-linter` quebra o CI se alguém furar.

**Quando trocar:** um contexto sai como serviço se precisar de ciclo de release próprio, de outra linguagem (por
exemplo, um modelo preditivo em outro runtime) ou de escala muito diferente. O custo é baixo porque ele já conversa por
evento.

## 4. Por que hexagonal, e onde

Hexagonal compensa quando há tecnologia externa instável em volta de uma regra que precisa ser testada sozinha.

- **Trocas já previstas:** fonte real e mock por integração; LLM hospedado agora e local no cliente; LangSmith agora e
  outra ferramenta on-premises depois; broker, se entrar fluxo bruto de radar.
- **A regra de alerta precisa de validação humana.** Com o domínio sem banco nem HTTP, o limiar definido pelo
  especialista vira teste de unidade, e o teste de mutação fica viável.
- **O mock deixa de ser improviso.** Mock e fonte real implementam a mesma porta e passam pela mesma suíte de contrato.
- **Vários agentes em paralelo.** Camadas com regra de dependência fixa reduzem conflito e dão critério objetivo ao
  Revisor.

Aplicação por contexto:

| Contexto | Forma | Motivo |
|---|---|---|
| `ingestao` | hexagonal completo | regra de normalização e muitas fontes externas |
| `alertas` | hexagonal completo | regra de negócio central, testada isolada |
| `assistente` | hexagonal completo | LLM e ferramentas trocam |
| `dados` | enxuto | leitura com filtro: a rota chama a função de consulta SQL direto |
| `conhecimento`, `identidade` | em aberto | forma definida na SPEC da rodada (seção 17) |

Camadas do hexagonal completo:
- `domain/`: entidades, portas (ABC) e erros. Não importa nada de fora.
- `application/`: casos de uso, com as portas injetadas pelo construtor.
- `infrastructure/`: adaptadores (repositório Postgres, conector HTTP, broker).
- `api/`: rotas finas. A composição dos adaptadores fica no `lifespan` de `app/main.py`.

Regra para criar porta: só onde existem duas implementações reais. Não se cria interface "para o futuro".

## 5. Contextos e dono de cada schema

Cada contexto é dono de um schema no Postgres e de um role de banco com permissão só nele.

| Contexto | Schema | Responsabilidade |
|---|---|---|
| Ingestão | `ingestao` | conectores, payload bruto, normalização para o formato canônico, outbox das leituras |
| Dados | `dados` | observações (séries temporais), território (municípios, geometrias, áreas de risco, infraestrutura, população) e ocorrências |
| Alertas | `alertas` | regras, avaliação e ciclo de vida do alerta |
| Conhecimento | `conhecimento` | documentos, trechos e embeddings do RAG |
| Assistente | `assistente` | agente LangGraph, tools, threads de chat |

Identidade é transversal: valida o JWT do Keycloak e resolve papel e organização. O dono dos filtros salvos e de uma
eventual tabela de organizações e municípios visíveis fica para a SPEC (seção 17).

## 6. Portas e adaptadores previstos

| Porta | Adaptadores | Observação |
|---|---|---|
| `FonteDeDados` | um real e um mock por fonte | é assim que os serviços falsos entram sem tocar no domínio |
| `Barramento` | RabbitMQ | limita a troca de broker a um adaptador |
| `ModeloDeLinguagem` | hospedado (protótipo), local (cliente) | endpoint compatível com OpenAI, definido em env |
| `Embedder` | local | a segunda implementação é o duplo de teste; confirmar na SPEC se a porta se justifica |

Padrões adotados: outbox transacional, consumidor idempotente (chave: fonte + estação + instante), camada
anticorrupção por fonte, regra de alerta como estratégia, e modelos de leitura para o painel.

## 7. Síncrono e assíncrono

**Síncrono (HTTP):** login, consultas, filtros e chat (resposta em streaming).

**Assíncrono (eventos no RabbitMQ):**

| Evento | Quem publica | Quem consome |
|---|---|---|
| `leitura.recebida` | conector, via outbox | worker de normalização |
| `leitura.normalizada` | worker de normalização | avaliação de alertas, acumulados do painel |
| `alerta.aberto` | alertas | painel de alertas |
| `alerta.encerrado` | alertas | painel de alertas |
| `documento.indexar` | conhecimento | worker de indexação do RAG |

O formato de cada evento é contrato e vai para `docs/contratos.md`.

**Painel de alertas:** atualização por polling com intervalo configurável (padrão 60 s). É o que foi pedido. SSE
alimentado pelos eventos de alerta é possível depois, e não está no escopo.

## 8. Por que RabbitMQ

- **Contra Redis Streams:** DLQ, retry com atraso e roteamento por tipo de evento teriam de ser escritos à mão. No
  RabbitMQ são nativos (quorum queue, dead-letter exchange, topic exchange). Conhecimento geral.
- **Contra Kafka:** o volume é baixo (estimativa da seção 3). Kafka compensa com log de alto volume e replay por muitos
  consumidores, e custa um cluster para o cliente operar.
- **Replay:** resolvido guardando o payload bruto no banco, não no broker.
- **Experiência:** já existem patterns medidos no vault do Gustavo, entre eles
  `consumidor-rabbitmq-pausa-canal-com-breaker-aberto`.
- **Quando rever:** se entrar fluxo bruto de radar ou satélite.

**Papel do Redis:** cache das consultas do painel e contadores de throttling. Não é broker nem fonte de verdade.

## 9. Resiliência e throttling

- **Saída, por fonte:** timeout calibrado pelo tempo normal de resposta, um cliente `httpx` por fonte (bulkhead),
  circuit breaker, retry com backoff e jitter, e token bucket respeitando o limite da fonte. Pattern do vault:
  `async-circuit-breaker-bulkhead-httpx`.
- **Breaker aberto:** o consumidor pausa o canal. A mensagem espera na fila sem gastar entrega.
- **Entrada:** limite por usuário e por IP, com contadores no Redis. Mais apertado em `/chat` (custo) e no login (força
  bruta).
- **LLM:** semáforo de concorrência e timeout. Se o LLM cair, painel e alertas continuam funcionando.

## 10. Banco de dados

Postgres com PostGIS e pgvector.

**Isolamento**
- Um schema por contexto, cada um com seu role.
- Não há schema por usuário. O dado é compartilhado e o recorte é por organização e município.
- Row-Level Security: a API abre a transação com `SET LOCAL` de usuário, organização e papel, e as políticas filtram.
  A aplicação conecta com role que não é dono das tabelas (conhecimento geral: o dono ignora RLS sem `FORCE`).
- Threads de chat e filtros salvos ficam restritos por `user_id`.
- O agente usa role somente leitura, só sobre views, com `statement_timeout`. O LLM nunca recebe conexão com escrita
  e usa tools tipadas, não SQL livre.

**Índices previstos**

| Tabela | Índice | Para quê |
|---|---|---|
| observações | composto `(estação, variável, instante DESC)` | últimas N leituras de uma estação |
| observações | partição mensal e BRIN no instante | varredura de intervalo longo |
| geometrias | GiST | interseção e proximidade |
| alertas | parcial `WHERE` ativo | painel de alertas |
| trechos do RAG | HNSW no embedding e GIN no `tsvector` | busca híbrida |

**Otimização**
- `pg_stat_statements` e `auto_explain` ligados.
- Paginação por keyset, não por `OFFSET`.
- Acumulados de chuva (1 h, 24 h, 72 h) pré-calculados pelo worker.
- Teste que falha se consulta crítica fizer varredura sequencial em tabela grande.
- Acesso por `psycopg` com SQL explícito e migrações versionadas, como no pattern do vault
  `hexagonal-fastapi-psycopg-composition-root`.

## 11. RAG

**Busca híbrida, não só embedding.** O domínio tem muito identificador exato (código de estação, protocolo, nome de
município, código COBRADE), em que o embedding erra e a busca lexical acerta.

- **Recuperação:** `tsvector` em português e pgvector, fundidos por Reciprocal Rank Fusion, com filtro de metadados
  (município, período, fonte) antes do ranking. Reranker local fica para depois.
- **Dado estruturado não é RAG.** "Quanto choveu em 72 h" e "quantas pessoas na área de risco" são tools que chamam os
  mesmos casos de uso do painel. RAG serve para documento: FIDE, planos de contingência, relatórios.
- **Embedding local desde o início.** Trocar o modelo de embedding depois obriga a reindexar tudo. O modelo é escolhido
  no spike (seção 17).
- **Toda afirmação do agente cita a fonte.** A descrição do projeto exige validação técnica humana; a forma dessa
  validação é da SPEC.

**GraphRAG: ainda não.**
- O grafo do domínio já existe no relacional e no PostGIS: município, bacia, rio, estação, área de risco, população,
  abrigo. Perguntas de vários saltos saem por join espacial e CTE recursiva.
- GraphRAG com extração por LLM é caro de indexar e difícil de atualizar, e pesa mais com LLM local.
- Critério de revisão: se o dataset de avaliação mostrar a busca híbrida falhando em perguntas que cruzam vários
  documentos, avalia-se Apache AGE no mesmo Postgres.

## 12. Autenticação e autorização

**Keycloak**, self-hosted.
- Senha, reset, bloqueio, MFA e rotação de sessão deixam de ser código do projeto.
- Órgão público tende a pedir federação com LDAP/AD e possivelmente gov.br. Conhecimento geral: o Keycloak faz essa
  ponte.
- SPA com Authorization Code + PKCE e token em memória (não em `localStorage`).
- A API valida assinatura por JWKS, `iss`, `aud` e `exp`.
- O realm é versionado como JSON em `infra/` e importado no boot.

A autorização não fica no Keycloak: papel e municípios visíveis são aplicados na API e no RLS.

## 13. Observabilidade

Duas camadas, com o mesmo `trace_id`.

**Aplicação (pilha Grafana, profile `obs` do compose)**
- **Logs:** `structlog` em JSON no stdout, com `trace_id`, rota e usuário em hash. Sem dado pessoal nem segredo. Vão
  para o Loki.
- **Métricas (Prometheus):** taxa, erro e latência por rota; profundidade de fila e tamanho da DLQ; estado do breaker
  por fonte; tokens e latência do LLM.
- **Métrica principal:** atraso de cada fonte (agora menos o instante da última leitura). Fonte parada sem aviso é a
  pior falha de um sistema de monitoramento.
- **Traces:** OpenTelemetry até o Tempo.
- **Alertas no Grafana:** fonte parada, DLQ maior que zero, p95 e taxa de erro.

**Agente (LangSmith Cloud, só no protótipo)**
- Trace, datasets, avaliações e prompts.
- A documentação do LangSmith descreve exportação por OpenTelemetry (`LANGSMITH_OTEL_ENABLED`). Usar esse caminho para
  compartilhar o `trace_id` com o Tempo é **não verificado**.
- LangSmith self-hosted existe só no plano Enterprise (fonte: docs.langchain.com/langsmith/self-hosted, lida em
  2026-12-08). A alternativa on-premises levantada foi Langfuse com LiteLLM; fica para depois do protótipo.

O profile `obs` é opcional em dev porque a máquina de desenvolvimento tinha 11 GB disponíveis em 2026-12-08. O consumo
da pilha não foi medido.

## 14. Integração com OpenUI

Fatos lidos nos READMEs e exemplos do repositório `thesysdev/openui` em 2026-12-08:
- Licença MIT. `@openuidev/react-ui` (0.18) e `@openuidev/react-lang` (1.x) exigem React 19 ou superior. Tailwind não
  é exigido. As versões publicadas no npm não foram conferidas.
- O modelo responde em OpenUI Lang, uma DSL de texto em streaming, não JSON.
- A biblioteca de componentes se define com `defineComponent` e `createLibrary`, e o prompt de sistema sai de
  `library.prompt()`.
- Há chat pronto (`AgentInterface`), tabela, gráficos, formulários e cards. Não há componente de mapa.

**Decisões de integração**
- **Endpoint próprio.** `POST /api/chat` no FastAPI devolve chunks no formato OpenAI Chat Completions em NDJSON
  (`application/x-ndjson`), como o exemplo `examples/app-frameworks/fastapi` do OpenUI. O LangGraph roda por trás.
- **Não usar `@openuidev/langchain`.** Ele exige um servidor agent-protocol-v2, que é o Agent Server do LangSmith. O
  Agent Server pede `LANGGRAPH_CLOUD_LICENSE_KEY` e saída para `beacon.langchain.com` (fonte:
  docs.langchain.com/langsmith/deploy-standalone-server), o que contraria on-premises.
- **Prompt de sistema.** No exemplo, o backend lê um `spec.json` gerado pela CLI
  (`openui generate src/library.ts --spec --out ...`). Seguir o mesmo caminho.
- **Mapa.** Componente próprio (MapLibre) registrado com `defineComponent`.
- **Chat por aba.** Um painel de chat só, com thread e contexto por aba. Montar vários `AgentInterface` na mesma página
  não está documentado.
- **Threads.** O armazenamento padrão do OpenUI é em memória e some no reload. Há uma interface `ThreadStorage` com 5
  métodos e um `restStorage`. As threads ficam no backend.

**Agente**
- LangGraph com `create_agent`, memória com `PostgresSaver`, e middleware de PII, aprovação humana e limite de chamadas
  (tudo MIT). Deep Agents fica adiado: serve para relatório longo com planejamento, não para chat por aba.
- Tools tipadas chamam os mesmos casos de uso do painel.

**Riscos não verificados**
- Um modelo que não seja o da Thesys gerar OpenUI Lang válido. O exemplo deles usa a API da Thesys com URL fixa no
  código, e nenhuma página lida cita outro provedor nem modelo local. A rodada do chat começa por um spike que mede
  isso.
- O mecanismo de tema do OpenUI (ver `DESIGN.md`).

## 15. Qualidade no CI

| Tema | Ferramentas |
|---|---|
| Testes | unidade no domínio; integração com Testcontainers (Postgres e RabbitMQ reais); contrato (a mesma suíte no mock e na fonte real); Playwright; avaliação do agente com dataset |
| Qualidade dos testes | cobertura de ramos por pacote; mutação nas regras de alerta |
| Legibilidade | `ruff` com limite de complexidade e de tamanho de função; `mypy` estrito; ESLint e `tsc` estrito |
| Arquitetura | `import-linter` (camadas e contextos) |
| Código morto e dependências | `vulture`, `deptry` (Python), `knip` (TypeScript) |
| Vulnerabilidade | `pip-audit`, `pnpm audit`, `semgrep`, `gitleaks`, `trivy` nas imagens, SBOM |

## 16. Decisões do Gustavo em 2026-12-08

1. **Stack:** Vite + React 19 no front; FastAPI + LangGraph em Python no back.
2. **Observabilidade do agente:** LangSmith Cloud, só no protótipo. Os traces saem do servidor nesse período.
3. **LLM:** só hospedado no protótipo, por endpoint configurável. O requisito on-premises não é provado no protótipo.
4. **Visual:** `DESIGN.md` da IBM (awesome-design-md) com as cores gaúchas.
5. **Broker:** RabbitMQ. Redis só para cache e throttling.
6. **Autenticação:** Keycloak com OIDC e PKCE.
7. **Observabilidade da aplicação:** OpenTelemetry, Prometheus, Loki, Tempo e Grafana.
8. **RAG:** busca híbrida com embedding local. GraphRAG decidido pelo dataset de avaliação.
9. **Código:** monólito modular, hexagonal por contexto, RLS, e os gates da seção 15 no CI.

O registro oficial de decisões é o `decisoes.md` do second brain (série D). Estas decisões estão lá como D1 a D10, numa
ordem diferente da desta lista; D11 é o modo autônomo do Maestri e D12, as portas próprias do projeto.

## 17. Em aberto

- **Adaptador do LLM hospedado.** O provedor é o Claude (API da Anthropic), decidido em 2026-12-08. Falta escolher,
  no spike da rodada 3, entre o SDK da Anthropic e o endpoint compatível com OpenAI.
- **Modelo de embedding local.** Escolha no spike, com um conjunto pequeno de avaliação em português.
- **Forma do contexto `conhecimento`** (hexagonal completo ou enxuto) e do `identidade`.
- **Dono dos filtros salvos** e da tabela de organizações e municípios visíveis.
- **Plataforma de CI.** O repo não tinha remoto em 2026-12-08.
- **Requisitos de domínio.** Dependem de meteorologistas, hidrólogos e geólogos. Limiares de alerta do protótipo são
  ilustrativos.
- **Corpus do RAG.** O S2iD não tem API (ver `docs/fontes-de-dados.md`).
