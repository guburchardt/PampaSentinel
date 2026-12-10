# Roadmap do protótipo

Este arquivo é **insumo, não SPEC**. A SPEC de cada rodada é escrita pelo Maestro com o Analista, na nota SPEC, a
partir daqui, e a aprovação segue o fluxo descrito no `AGENTS.md`. Os critérios abaixo são rascunho: a SPEC pode
cortar, dividir ou reescrever.

O título de cada rodada tem a forma `## [ ] Rodada N: título` e vira `## [x] …` no fechamento. A rotina "Ciclo"
(`scripts/maestri-ciclo.sh`) lê esse formato para achar a próxima rodada: não mude.

Leia antes: `AGENTS.md` (stack, comandos-alvo, estrutura e convenções), `docs/arquitetura.md` (o porquê de cada
escolha) e `docs/fontes-de-dados.md` (o que foi testado em cada fonte).

## O que o protótipo entrega

- Login.
- Painel de consulta dos dados, com filtros.
- Painel de alertas que se atualiza a cada intervalo configurável.
- Um chat por aba, com resposta em interface gerada pelo OpenUI.

Abas previstas: Visão geral (mapa), Alertas, Meteorologia, Hidrologia, Ocorrências, População e vulnerabilidade.

## Premissas que valem para todas as rodadas

- **Os requisitos de domínio ainda não foram colhidos.** Dependem de meteorologistas, hidrólogos e geólogos. Limiares
  de alerta, variáveis e fontes definitivas do protótipo são ilustrativos e devem ser fáceis de trocar.
- **Dados:** API pública onde respondeu no teste de 2026-12-08, mock onde não respondeu.
- **LLM hospedado e LangSmith Cloud** só no protótipo, por decisão do Gustavo. O requisito on-premises não é provado
  aqui.
- **Os comandos do `AGENTS.md` são comandos-alvo.** A rodada 1 os torna reais com esses nomes.
- **Máquina de desenvolvimento:** 11 GB de memória disponíveis em 2026-12-08. O consumo da pilha completa não foi
  medido; a observabilidade sobe por profile opcional.

## Ordem

| Rodada | Nome | Depende de |
|---|---|---|
| 1 | Fundação | nada |
| 2 | Ingestão, alertas e painel | 1 |
| 3 | Chat com OpenUI | 1 e 2 |
| 4 | Prompt e avaliação (LangSmith e Langfuse) | 3 |
| 5 | RAG híbrido com avaliação | 4 |

---

## [x] Rodada 1: Fundação

**Objetivo:** ter o esqueleto do sistema rodando de ponta a ponta, com login real e os gates de qualidade ativos, sem
nenhuma regra de negócio.

**Entra**
- Scaffold de `backend/`, `frontend/`, `mocks/` e `infra/` conforme a seção Estrutura do `AGENTS.md`, com os três
  processos (API, worker, scheduler) subindo vazios.
- `infra/compose.yml` com Postgres (PostGIS e pgvector), RabbitMQ, Redis e Keycloak; realm do Keycloak versionado em
  JSON e importado no boot.
- Profile `obs` com OpenTelemetry Collector, Prometheus, Loki, Tempo e Grafana; log em JSON com `trace_id`.
- Login de ponta a ponta: SPA com Authorization Code + PKCE, API validando o JWT, uma rota protegida e o app shell
  com as abas vazias, no visual do `DESIGN.md`.
- Tela de login do Keycloak no tema do app (tokens do `DESIGN.md`, pt-BR), pedido do Gustavo em 2026-12-08 (CA-10 da
  SPEC).
- Gates do `AGENTS.md` rodando: lint, type-check, testes, `import-linter`, código morto, dependências e
  vulnerabilidade. Health checks de vida e de prontidão.

**Não entra**
- Conector, regra de alerta, tela com dado, chat, RAG.
- Schema de negócio além do mínimo para provar migração e RLS.

**Critérios de aceite (rascunho)**
1. `docker compose -f infra/compose.yml up -d` deixa Postgres, RabbitMQ, Redis e Keycloak saudáveis em
   `docker compose ps`.
2. `SELECT extname FROM pg_extension` lista `postgis` e `vector`.
3. `curl` no health de vida devolve 200; o de prontidão devolve 200 com as dependências no ar e falha quando o
   Postgres é parado.
4. Rota protegida devolve 401 sem token e 200 com token emitido pelo Keycloak; um E2E no navegador faz login e vê o
   app shell.
5. Todos os comandos de teste, lint, type-check e build do `AGENTS.md` terminam limpos, e o `import-linter` falha
   quando um teste injeta um import proibido.
6. Com `--profile obs`, uma requisição à API aparece como métrica no Prometheus e como linha de log com `trace_id` no
   Loki.

**Dependências**
- Nenhuma de rodada anterior.
- Plataforma de CI: em aberto (o repo não tinha remoto em 2026-12-08). Os gates precisam rodar localmente de qualquer
  forma.

**Riscos**
- Memória da máquina com todos os containers no ar (não medido).
- Variáveis de bootstrap do Keycloak mudaram de nome na versão 26 (pattern do vault
  `keycloak-26-bootstrap-admin-env-vars`).
- Escopo grande para uma rodada: a SPEC pode dividir em fundação de aplicação e fundação de observabilidade.

---

## [ ] Rodada 2: Ingestão, alertas e painel

**Objetivo:** dado real e dado falso entrando pelo mesmo caminho, virando alerta e aparecendo nos painéis.

**Entra**
- Conectores das fontes diretas (Open-Meteo previsão e vazão, INMET estações e avisos, IBGE municípios, malhas e
  Censo) e mocks em `mocks/` para CEMADEN, S2iD e ANA, todos atrás da porta `FonteDeDados`.
- Caminho assíncrono completo: scheduler dispara, conector grava payload bruto e outbox, RabbitMQ entrega, worker
  normaliza de forma idempotente, com DLQ.
- Resiliência por fonte: timeout, bulkhead, circuit breaker, retry e limite de taxa; consumidor pausa com o breaker
  aberto.
- Proveniência de todo dado (base da rastreabilidade da IA, pedido do Gustavo em 2026-12-08): cada observação,
  ocorrência e alerta guarda a fonte, o identificador externo (estação, protocolo), o instante da medição, o instante
  da coleta, o id do payload bruto e a versão do normalizador; o alerta guarda a regra, a versão dela e as leituras
  que o dispararam. O payload bruto é imutável.
- Regras de alerta ilustrativas no contexto `alertas`, com abertura e encerramento por evento.
- Painel de consulta com filtros (município, período, variável, fonte), painel de alertas com polling configurável
  (padrão 60 s) e mapa na Visão geral. RLS por organização e município. Throttling de entrada.

**Não entra**
- Chat e RAG.
- Limiares validados por especialista.
- Radar, satélite e análise preditiva.
- Atualização do painel por SSE.

**Critérios de aceite (rascunho)**
1. A suíte de contrato de cada fonte passa no mock; nas fontes diretas, a mesma suíte passa contra a fonte real quando
   chamada com o marcador de rede.
2. Entregar a mesma leitura duas vezes resulta em uma linha só; uma mensagem inválida termina na DLQ e a métrica da
   DLQ sobe.
3. Com o mock de uma fonte devolvendo erro, o breaker abre, o consumidor para de consumir e nenhuma mensagem gasta
   entrega; ao voltar, o consumo retoma.
4. Uma leitura acima do limiar ilustrativo abre um alerta, e o painel de alertas o mostra em até um intervalo de
   polling, sem recarregar a página (E2E).
5. Usuário de um município não vê dado restrito de outro, provado por teste que consulta direto no banco com o role
   da aplicação.
6. As consultas críticas do painel não fazem varredura sequencial nas tabelas grandes (teste por `EXPLAIN`), e a
   métrica de atraso por fonte existe no Prometheus.
7. De qualquer valor do painel e de qualquer alerta, uma consulta chega ao payload bruto que o originou (fonte, id
   externo, instantes, versão do normalizador e, no alerta, regra e leituras); um teste percorre o caminho de ponta a
   ponta.

**Dependências**
- Rodada 1.
- Skill `contrato-externo` para cada conector. Os campos de `docs/fontes-de-dados.md` são parciais.
- Mutação nas regras de alerta, conforme a tabela de qualidade da arquitetura.

**Riscos**
- Termos do Open-Meteo: gratuito só para uso não comercial.
- Respostas do INMET e do IBGE foram lidas truncadas; o formato completo precisa ser conferido.
- Endpoint de valores do Censo (agregado 4714) não foi testado.
- Volume de trabalho: a SPEC pode dividir em ingestão e alertas de um lado, painéis de outro.

---

## [ ] Rodada 3: Chat com OpenUI

**Objetivo:** em cada aba, o usuário pergunta em português e recebe uma resposta em componentes (tabela, gráfico,
mapa, cartão de alerta) montada pelo agente a partir dos mesmos dados do painel.

**Começa por um spike.** Antes de qualquer outra tarefa, medir se o LLM hospedado escolhido gera OpenUI Lang válido
com a biblioteca de componentes do projeto: taxa de respostas que o parser aceita, em um conjunto fixo de perguntas.
Esse ponto não foi verificado e é o maior risco do protótipo. Taxa baixa é escalação, tratada como o `AGENTS.md`
manda.

**Entra**
- `POST /api/chat` no FastAPI, devolvendo chunks no formato OpenAI Chat Completions em NDJSON, como o exemplo FastAPI
  do OpenUI. O pacote `@openuidev/langchain` não é usado (motivo em `docs/arquitetura.md`, seção 14).
- Agente LangGraph com `create_agent`, memória com `PostgresSaver`, middleware de PII e de limite de chamadas, e tools
  tipadas que chamam os casos de uso do painel com role somente leitura.
- Biblioteca de componentes do OpenUI: os prontos (tabela, gráficos, cartões) e os próprios (mapa e cartão de alerta),
  com o prompt de sistema gerado pela CLI do OpenUI.
- UI gerada bonita e coerente com o produto (pedido do Gustavo, 2026-12-08): todo componente do OpenUI, pronto ou
  próprio, usa os tokens do `DESIGN.md` (tokens.css como fonte única), com severidade de alerta na escala própria
  (rótulo e ícone, D4). Cada componente tem descrição e exemplos no prompt dizendo quando usar e quando não usar
  (ex.: série temporal → gráfico de linha com unidade e período; comparação entre municípios → tabela ordenada;
  área de risco → mapa). Uma galeria de referência mostra cada componente renderizado com dado de exemplo.
- Rastreabilidade de toda resposta da IA (pedido do Gustavo, 2026-12-08): registro de auditoria próprio, no schema
  `assistente`, só de inserção (a role da aplicação não tem UPDATE nem DELETE), com id da resposta, `trace_id` (o
  mesmo no Tempo, no LangSmith e no Langfuse), usuário em hash e organização, aba, versão do prompt, modelo e
  parâmetros, cada tool chamada com entrada e saída, e os ids de proveniência dos dados usados (rodada 2). Na tela,
  cada componente gerado mostra fonte e horário do dado e um "ver rastreio" que abre essa cadeia. O registro não
  depende das ferramentas externas, que são do protótipo.
- Guardrails (aprovados pelo Gustavo em 2026-12-08; a lista é viva, ver rodada 4):
  - Entrada: limite de requisições por usuário e de tamanho da mensagem; dado pessoal (CPF, telefone, nome)
    mascarado antes do LLM e do trace (middleware de PII do LangChain, com reconhecedor de CPF próprio).
  - Tools: só tools tipadas, sem SQL livre; lista de tools liberadas por aba; role somente leitura sobre views com o
    RLS do próprio usuário (o agente não vê o que o usuário não vê); `statement_timeout`; limite de chamadas de tool
    por turno.
  - Saída: OpenUI validado pelo parser; todo número exibido conferido contra o resultado de uma tool; citação
    obrigatória quando vem de documento; dado pessoal mascarado também na saída.
  - Comportamento: o agente só consulta e explica, nunca executa ação; recomendação sobre evacuação, alerta oficial ou
    decisão operacional sai marcada "requer validação técnica"; fora do escopo → recusa educada.
  - Operação: semáforo, timeout e breaker na frente do LLM; LLM fora não derruba os painéis.
  - Bibliotecas: middleware do LangChain, Pydantic e verificadores próprios. NeMo Guardrails e Guardrails AI ficam
    fora, salvo se o eval da rodada 4 mostrar falha que eles resolvam.
- Políticas em `docs/politicas-ia.md` (criado nesta rodada): dados e LGPD (nenhum dado pessoal ao LLM nem ao trace;
  envio a serviço externo só no protótipo); uso (a IA assessora, não decide; validação técnica humana obrigatória);
  retenção (sugestão: auditoria 5 anos, trace externo 30 dias, a confirmar com o órgão); recusa e escalação (temas
  recusados e a quem encaminhar); mudança de prompt ou de guardrail só com eval aprovado e versão registrada.
- Validação da saída: o parser do OpenUI confere cada resposta; resposta inválida volta ao modelo com o erro, uma
  vez, e depois cai num texto simples tratado. Os números exibidos têm de vir das tools (nada inventado).
- Um painel de chat com thread e contexto por aba, threads guardadas no backend por usuário.
- Trace de cada conversa no LangSmith Cloud e no Langfuse; semáforo de concorrência na frente do LLM. A avaliação
  completa é da rodada 4; aqui entra só o conjunto de perguntas de referência que o E2E usa.

**Não entra**
- RAG sobre documentos.
- LLM local.
- Deep Agents e relatório longo.
- Substituição do LangSmith por ferramenta on-premises.

**Critérios de aceite (rascunho)**
1. Relatório do spike com a taxa de OpenUI Lang válido no conjunto fixo, o comando que o reproduz e a saída.
2. Em cada uma das 6 abas, uma pergunta de referência devolve uma resposta que o parser do OpenUI aceita e que usa ao
   menos um componente de dado (E2E).
3. A thread de uma aba não aparece em outra aba nem para outro usuário.
4. O agente não consegue escrever no banco: um teste tenta uma escrita pela conexão do agente e recebe erro de
   permissão.
5. Todo componente renderizado (galeria e respostas do E2E) passa no teste de paridade de tokens e no axe sem violação
   séria; capturas em 1440 e 360 px conferidas pelo QA contra o `DESIGN.md`.
6. Com o LLM fora do ar, o chat mostra erro tratado e os painéis seguem respondendo.
7. Resposta com OpenUI Lang inválido: o teste prova o reenvio com o erro e o texto simples no fim; número exibido que
   não veio de uma tool reprova o teste.
8. Rastreabilidade: para uma resposta do E2E, um comando parte do id da resposta e devolve prompt (versão), modelo,
   tools com entrada e saída e os payloads brutos de cada número exibido; o mesmo `trace_id` existe no Tempo, no
   LangSmith e no Langfuse; UPDATE ou DELETE no registro pela role da aplicação → erro de permissão; o "ver rastreio"
   da tela mostra a mesma cadeia (E2E).
9. Cada guardrail da lista tem ao menos um caso no conjunto de referência que prova que ele barra (e um que prova
   que o uso legítimo passa); o `docs/politicas-ia.md` existe e cita o guardrail que aplica cada política.

**Dependências**
- Rodadas 1 e 2.
- LLM: Claude pela API da Anthropic (`claude-haiku-5-5` nos testes rápidos, `claude-sonnet-5-5` nos finais). A chave
  está no `.env` desde 2026-12-08 e vale 7 dias.
- Chave do LangSmith Cloud e renovação da chave do Claude: ações do Gustavo, registradas em `PARA_GUSTAVO.md`, que
  também diz o que fazer se elas faltarem.

**Riscos**
- OpenUI Lang válido com o modelo escolhido (não verificado).
- Mecanismo de tema do OpenUI para aplicar o `DESIGN.md` (não verificado).
- O exemplo FastAPI do OpenUI usa URL da Thesys fixa no código; apontar para outro provedor é mudança de código (lido
  no exemplo, não testado).
- `react-ui` 0.18 precisa ser atualizado junto com `react-lang` 1.x e com o prompt do servidor (limitação declarada no
  README).

---

**Notas do fechamento da Rodada 1 (2026-12-10), para o Analista e o Arquiteto desta rodada**
- Qualquer role do banco consegue dar `set_config` em `app.organizacao_id`: a role do agente e as tools não podem definir
  a organização; só a transação da API (risco da SEG-R1-A2).
- Chave de auditoria do agente: id gerado no servidor, com RLS.
- Propagação W3C de saída (`traceparent`) só no outbox e no worker; a API não aceita contexto de trace de entrada (POL4).

## [ ] Rodada 4: Prompt e avaliação (LangSmith e Langfuse)

Pedido do Gustavo em 2026-12-08: validar o melhor prompt no Langfuse junto com o LangSmith, com eval completo por
dataset, técnicas de prompt engineering e bibliotecas de refinamento e validação de prompt.

**Objetivo:** escolher o prompt do agente por medição, não por impressão: versões de prompt comparadas no mesmo
dataset, nas duas ferramentas, com a vencedora fixada e uma guarda de regressão.

**Entra**
- Langfuse self-hosted num profile próprio do compose (`llmops`), coerente com o caminho on-premises; trace e score
  nos dois (LangSmith Cloud e Langfuse) a partir da mesma execução. Se a memória não couber (medir), Langfuse Cloud,
  com a chave como ação do Gustavo no `PARA_GUSTAVO.md`.
- Dataset versionado no repo, em português, com perguntas de referência por aba, casos de borda (pergunta ambígua,
  município inexistente, período sem dado), pedidos fora do escopo e tentativas de prompt injection; cada item com a
  resposta esperada (tools chamadas, componente esperado, números de referência).
- Avaliação em três camadas: determinística (parser do OpenUI, tool certa, números iguais aos da tool, componente
  esperado); LLM-as-judge com rubrica escrita (utilidade, fidelidade aos dados, adequação do componente, clareza
  em pt-BR), calibrado contra uma amostra rotulada à mão pelo Maestro; visual (captura renderizada, axe e paridade
  de tokens).
- Prompt engineering: prompt de sistema com papel, regras e exemplos (few-shot) por tipo de pergunta, instruções de
  formato derivadas da biblioteca do OpenUI, e versões comparadas lado a lado. Otimização automática com biblioteca
  de refinamento (candidatas: DSPy, promptfoo; escolha e contrato no spike desta rodada, pela skill
  `contrato-externo`).
- Red team com os casos de injection e fora do escopo (candidata: promptfoo).
- Lista de guardrails viva, decidida por eval (pedido do Gustavo, 2026-12-08): o que o agente pode fazer e o que é
  barrado muda nos dois sentidos, liberando o que o eval mostra seguro e útil e barrando o que o red team mostra
  perigoso. Toda mudança entra com casos novos no dataset (um que prova o bloqueio, um que prova o uso legítimo), o
  eval antes e depois no relatório, e a versão da lista registrada no `docs/politicas-ia.md` e no registro de
  auditoria. Mudança que piora a camada determinística ou o red team não entra.
- Guarda de regressão: um subconjunto do eval roda no `make gates` com respostas gravadas (sem custo de LLM); o eval
  completo roda por comando, com o modelo final (`claude-sonnet-5-5`).
- Custo e latência por versão de prompt registrados nas duas ferramentas.

**Não entra**
- Troca do modelo hospedado ou LLM local.
- RAG (rodada 5).

**Critérios de aceite (rascunho)**
1. Um comando roda o eval completo e o mesmo experimento aparece no LangSmith e no Langfuse, com o mesmo número de
   itens e as notas por item.
2. Ao menos 3 versões de prompt comparadas; a vencedora tem a maior nota média sem piorar a camada determinística, e
   o relatório traz a tabela das versões.
3. O LLM-as-judge concorda com a amostra rotulada à mão acima de um limiar definido na SPEC.
4. Os casos de injection e fora do escopo não fazem o agente sair do papel nem chamar tool indevida (red team limpo).
5. O `make gates` falha quando uma mudança de prompt derruba o subconjunto gravado abaixo do piso.
6. Ao menos uma mudança na lista de guardrails (liberação ou bloqueio) feita pelo fluxo acima, com o eval antes e
   depois no relatório; uma mudança que piora o red team é recusada pelo comando de eval.

**Dependências**
- Rodada 3.
- Chave do LangSmith no `.env` (feito em 2026-12-08). Langfuse self-hosted não pede ação humana; o Cloud pede.

**Riscos**
- Memória: o Langfuse self-hosted (v3) sobe vários serviços; o consumo não foi medido nesta máquina.
- Enviar o mesmo trace às duas ferramentas a partir do LangGraph não foi verificado.
- LLM-as-judge com viés a favor do próprio modelo; mitigação: calibração com a amostra rotulada.

---

## [ ] Rodada 5: RAG híbrido com avaliação

**Objetivo:** o agente responde perguntas sobre documentos citando a fonte, e a qualidade da recuperação é medida por
um dataset.

**Entra**
- Contexto `conhecimento`: ingestão de documento, divisão em trechos, embedding local e indexação pelo evento
  `documento.indexar`.
- Busca híbrida: `tsvector` em português e pgvector, fusão por Reciprocal Rank Fusion, filtro de metadados antes do
  ranking.
- Tool de recuperação no agente, com citação obrigatória da fonte na resposta. A citação entra no registro de
  auditoria da rodada 3: documento, versão, trecho (id e posição) e modelo de embedding usado na indexação.
- Dataset de avaliação da recuperação e da resposta, rodando por comando, no mesmo arcabouço da rodada 4 (LangSmith e
  Langfuse), com métricas de recuperação (acerto nos primeiros k, MRR) e de resposta (fidelidade ao trecho citado,
  relevância do contexto).
- Registro do resultado que decide o próximo passo: manter a busca híbrida, acrescentar reranker local ou avaliar
  grafo (Apache AGE).

**Não entra**
- GraphRAG com extração por LLM.
- Reranker, a menos que o dataset mostre necessidade.
- Ingestão automática do S2iD (não tem API).

**Critérios de aceite (rascunho)**
1. Um documento enviado fica recuperável depois do processamento do evento, sem reiniciar nada.
2. Uma pergunta com identificador exato (código de estação ou nome de município) recupera o trecho certo entre os
   primeiros resultados, e uma pergunta parafraseada também; os dois casos estão no dataset.
3. Toda resposta do agente baseada em documento traz a citação, e um teste falha quando ela falta.
4. O dataset roda por um comando e imprime as métricas de recuperação; os valores mínimos são definidos na SPEC.
5. O filtro de metadados respeita o RLS: um usuário não recupera documento restrito a outra organização.

**Dependências**
- Rodada 4.
- Modelo de embedding local, escolhido em spike com um conjunto pequeno em português (em aberto).
- Corpus de documentos do protótipo: em aberto. Sem API do S2iD, a origem é exportação manual ou documentos de
  exemplo.

**Riscos**
- Trocar o modelo de embedding depois obriga a reindexar tudo.
- Sem documentos reais e sem especialista, o dataset de avaliação pode não representar o uso.
- Forma do contexto `conhecimento` (hexagonal completo ou enxuto) ainda não decidida.

---

## Fora do protótipo

Registrado para não entrar por engano em nenhuma rodada:
- LLM local e prova do requisito on-premises.
- Desligar o LangSmith Cloud: o Langfuse entra ao lado dele na rodada 4, não no lugar.
- Análise preditiva, radar e satélite.
- Federação do Keycloak com LDAP/AD ou gov.br.
- Qualquer limiar ou regra validada pela equipe de domínio.
