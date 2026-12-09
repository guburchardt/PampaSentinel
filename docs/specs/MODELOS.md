# Modelos das notas e arquivos do Maestri

Ponto de partida de cada rodada. No fechamento, o Maestro arquiva a rodada em `<SPECS>/` e recomeça as notas a partir
daqui (`maestri note write`), nunca do conteúdo da rodada anterior. A primeira linha de cada bloco é o nome da nota:
mantenha-a, porque nota sem nome fixo segue a primeira linha. `<SPECS>` é `docs/specs` (modo versionado) ou
`.maestri/specs` (modo local).

Ligações: SPEC → DECISÕES → RELATÓRIOS é a corrente dos recrutas (cada recruta ligado à SPEC). QUADRO, PARA_GUSTAVO e
PERGUNTAS DE PRODUTO ficam ligados só ao Maestro.

## SPEC (nota ligada a `<SPECS>/SPEC.md`: mesmo conteúdo; nunca edite o arquivo direto)

```markdown
# SPEC
Escrita: Maestro (os critérios e os exemplos vêm do Analista). O Gustavo trava a nota depois do Gate 1.
Feature: <projeto ou feature> · Status: RASCUNHO | APROVADA 🔒

## Objetivo
O problema e o resultado esperado, em 2 a 4 linhas.

## Usuários e contexto

## Escopo
- Dentro:
- Fora:

## Critérios de aceite
- [ ] CA-1 — Dado …, quando …, então …
  - Exemplos (aprovados pelo Gustavo): <entrada> → <resultado que se vê; com os números, quando a regra calcula ou tem limite>
  - Cenário adversarial: <o que um usuário real faria de estranho> → <resultado esperado>
  - Artefato final: <arquivo ou tela que o usuário recebe> · conferido por: <como>

## Requisitos não funcionais
Performance, segurança, acessibilidade, compatibilidade, LGPD…

## Restrições e premissas
O que não foi confirmado: [PREMISSA].

## Riscos e perguntas em aberto
```

## DECISÕES (nota)

```markdown
# DECISÕES
Escrita: Arquiteto (ou o Maestro, numa rodada sem Arquiteto). Recrutas leem só as seções citadas no cartão.

## Visão geral

## Contratos
Curtos: rota, campos e erros. O texto completo vai para o documento de contratos do projeto (ver AGENTS.md).

## Modelo de dados

## Lições aplicáveis (vault)
- `patterns/<arquivo>.md` — por que importa aqui
- `mistakes/<arquivo>.md` — o que evitar

## Regras e donos
| Regra | Módulo dono | Consumidores | Teste de domínio |
|-------|-------------|--------------|------------------|

## Faixas
| Faixa | Executor | Pasta (Ground ou floor) | Banco/portas, se floor | Tarefas |
|-------|----------|-------------------------|------------------------|---------|
| A | Backend | Ground | — | T-01, T-03 |

Regras: no máximo 3 em paralelo; carga parecida; floor só quando duas faixas mexem no mesmo app; dependência entre
faixas só pelo branch da rodada; em UI, o componente canônico sai primeiro.

## Plano de tarefas
| ID | Tarefa | Faixa | Role | Risco | Arquivos (dono) | Depende de | CAs |
|----|--------|-------|------|-------|-----------------|------------|-----|

Risco: baixo (texto, estilo, refatoração) · médio (regra, tela, fluxo) · alto (auth, dado pessoal, dinheiro, migração,
contrato entre apps, artefato entregue ao usuário).

## Decisões
Numeração e registro: os de "Decisões novas" no AGENTS.md (no padrão do kit, a série D, continuando do último número do
`decisoes.md` do second brain). No fechamento, o Maestro leva a decisão, o porquê e as alternativas para esse registro, e
o contrato para o documento de contratos do projeto.

### D<n> — <título> (<data>)
- Contexto:
- Decisão:
- Alternativas consideradas:
- Consequências:
```

## QUADRO (nota, só do Maestro)

```markdown
# QUADRO
Escrita: só o Maestro, uma edição por ENTREGA processada.

| ID | Tarefa | Dono | Faixa/pasta | Risco | Lentes (feitas/previstas) | Status | Ciclo | ENTREGA |
|----|--------|------|-------------|-------|---------------------------|--------|-------|---------|
| T-01 | | | | | | Backlog | 0/3 | |

Status: Backlog → Em andamento → QA → Revisão → Pronto p/ Land → Concluído · Bloqueado

## Bloqueios e decisões pendentes

## Log (só gates, bloqueios e escalações; mais recente primeiro)
- <data e hora> — …
```

## RELATÓRIOS (nota)

```markdown
# RELATÓRIOS
Escrita: QA, Revisor, Segurança e Maestro, só acrescentando acima da âncora final, com `maestri note edit` (nunca
`note write`). Só achados com ID; o resto fica nos arquivos de ENTREGA.

## [REV-T01-1] <título> — 🔴 — lente: <…> — etapa: <tarefa|gate> — <data>
Cenário: … · Esperado: … · Obtido: … · Prova: <comando e saída, ou mutante>
Reverificado: <quem, quando, prova> | pendente

## Escapes (teste manual do Gustavo)
### [ESC-1] <o que> — categoria: <semântica|UI|contrato|processo|…> — devia ter sido pego em: <gate> — por que não: <…> — checagem criada: <teste, gancho ou script> | só texto, porque: <…>

<!-- fim -->
```

## PERGUNTAS DE PRODUTO (nota, só do Maestro e do Gustavo)

```markdown
# PERGUNTAS DE PRODUTO
Escrita: Maestro (pergunta) e Gustavo (resposta). Uma decisão por bloco; o item fica parado até a resposta.

## P-1 — <título> (<data>) · tarefa <ID> · ABERTA | RESPONDIDA
Exemplo: com <entrada>, a tela ou o arquivo mostra <resultado>.
Opções: A) … B) … · Recomendação: …
Resposta do Gustavo:
```

## CARTÃO DE TAREFA (arquivo `.maestri/cartoes/<ID>.md`)

```markdown
CARTÃO <ID> | Role: … | Faixa: … | Risco: … | Pasta: <Ground ou caminho do floor> | Branch: …
Objetivo: resultado esperado em 1-2 frases.
Ler: SPEC CA-… (com os exemplos); DECISÕES §… e a linha <ID> do plano; D… do vault; RELATÓRIOS <IDs>.
Pode alterar: … | Não pode alterar: … (inclui os testes de aceitação do QA)
Antes: <passo prévio, se houver>
Verificar: <comandos do AGENTS.md §Comandos, ou específicos>
Commit: sim, no branch da tarefa | não (deixe no working tree e liste os arquivos na ENTREGA)
Navegador: Playwright em subagente | Portal "<nome>" | nenhum
Entrega: .maestri/entregas/<ID>-<Nome>.md e aviso ao Maestro (ver role).
```
Recruta agy: acrescente "Decisões:" com o texto curto das D que importam.
Cartão de correção: o arquivo se chama `<ID da tarefa de origem>-FIX<n>.md` (n é o ciclo da tarefa: 1, 2, 3, seja qual
for o achado). O gancho `barra-ciclo.sh` do kit nega o envio do quarto.

## CARTÃO DE VERIFICAÇÃO (arquivo `.maestri/cartoes/<ID>-verificacao.md`)

```markdown
VERIFICAÇÃO <ID> | Role: Revisor | QA | Segurança | Faixa: … | Lente: … | Risco: …
Pasta: … | Commits: <base>..<head> | Ambiente: <banco e portas do verificador>
Ler: SPEC CA-… (com os exemplos); DECISÕES §…; D… do vault.
Não ler antes do veredito: a ENTREGA do executor, o QUADRO e o RELATÓRIOS.
Entrega: .maestri/entregas/<ID>-<Nome>.md e aviso ao Maestro.
```
Sem dica do que procurar, sem placar de outros verificadores e sem tirar os meios de provar.
`Faixa:` é a do plano, a mesma do cartão de tarefa (cartão de SPEC e de desenho não têm faixa). O gancho
`exige-clear.sh` lê a faixa e a lente do cabeçalho para saber se o cartão continua o anterior.
Tarefa com `Commit: não`: acrescente `Árvore: sem commit — alterados: <arquivos>; novos: <arquivos>`.
Em projeto com Juiz, o cartão do QA leva também: `Prova: .maestri/entregas/PROVA-<faixa>.md, CA-…`.

## PROVA (arquivo `.maestri/entregas/PROVA-<faixa>.md`, do QA; só em projeto com Juiz)

```markdown
PROVA <faixa> — QA — <data e hora> — commits <base>..<head>
Pasta: <Ground ou o caminho do floor, igual à Pasta do cartão>

## CA-1 — <título do CA>
Exemplo: <entrada> → <resultado esperado> (copiado da SPEC)
Teste: <arquivo do teste>::<nome do teste>
Comando: <comando que roda só esse teste>
Vermelho: <saída do teste falhando> (antes da implementação, commit <hash> | regra removida numa cópia)
Verde: <saída do teste passando no head>
Uso real: <roteiro ou comando que usou o produto> → <.maestri/capturas/<ID>/arquivo: captura, resposta salva ou artefato>
```
Uma seção por CA. `Vermelho` e `Uso real` aceitam "não se aplica — <motivo>"; o Juiz decide se o motivo vale.
O `confere-prova.sh` do kit diz se falta campo, se o nome do teste está no arquivo citado e se o arquivo do uso real
existe. O teste é procurado na `Pasta:` da PROVA (teste que só existe no floor não está no Ground). "falhou",
"passou" e "conferido" não passam: vão o comando e a saída.

## CARTÃO DE JULGAMENTO (arquivo `.maestri/cartoes/<faixa>-julgamento.md`; só em projeto com Juiz)

```markdown
JULGAMENTO <faixa> | Role: Juiz | Risco: …
Pasta: … | Commits: <base>..<head> | Ambiente: <banco e portas do Juiz>
CA: CA-1, CA-2, …  (todos os CA das tarefas da faixa, pela coluna CAs do plano)
Outras faixas: CA-3 (faixa B), … | nenhuma  (os demais CA da SPEC; o script recusa CA da SPEC fora das duas linhas)
Prova: .maestri/entregas/PROVA-<faixa>.md
Ler: SPEC CA-… (com os exemplos). Não ler: ENTREGA de ninguém, QUADRO, RELATÓRIOS, cartão de tarefa.
Verificar: <comandos do AGENTS.md §Comandos para rodar os testes da PROVA>
Entrega: .maestri/entregas/<faixa>-julgamento-Juiz.md e aviso ao Maestro.
```
Rejulgamento: cartão novo, `<faixa>-rejulgamento<n>.md`, com os CA reprovados ou não julgados em `CA:` e mais a linha
`Rodar de novo: CA-…` com os já aprovados da faixa. Veredito na ENTREGA do Juiz: uma linha por CA, `CA-1: PRONTO`.
No fim da rodada, `confere-prova.sh --rodada <raiz>` confere que todo CA da SPEC tem PRONTO no último cartão de
julgamento da faixa (rejulgamento sem ENTREGA derruba o PRONTO anterior), que a ENTREGA do Juiz diz
`VEREDITO: PRONTA — head <o head do cartão>` e que nenhum arquivo julgado mudou depois desse head.

## ENTREGA (arquivo `.maestri/entregas/<ID>-<Nome>.md`)

```markdown
ENTREGA <ID> — <Nome> — <data e hora>
STATUS: EM ANDAMENTO | CONCLUÍDO | BLOQUEADO | PRECISA DE DECISÃO
VEREDITO: <só em verificação, reverificação e julgamento: o veredito da role e os IDs dos 🔴>
RESUMO:
ARQUIVOS/COMMITS:
EVIDÊNCIA:
NÃO VERIFICADO:
DECISÕES E RISCOS:
PRÓXIMO PASSO:
```
STATUS diz se o cartão terminou; VEREDITO diz o resultado. Revisão que reprova termina com `STATUS: CONCLUÍDO` e
`VEREDITO: MUDANÇAS NECESSÁRIAS — REV-T01-1`. Cartão de implementação ou de correção não leva a linha.
ENTREGA de cartão de correção: na EVIDÊNCIA, para cada ID, `Teste: <arquivo>::<nome>`, `Vermelho: <comando e saída
antes da correção>` e `Verde: <comando e saída depois>`; ou `Sem comportamento: <motivo>` quando a correção não muda
comportamento. O `confere-correcao.sh` do kit confere.

## MAPA (arquivo `docs/specs/MAPA.md`, ou `.maestri/specs/MAPA.md` em repo de time)

```markdown
# MAPA — funcionalidades nas palavras do usuário
Uma seção por funcionalidade. Escreve: o QA, ao aprovar a faixa. Leem: Analista, QA e Juiz.

## F-01 — <o nome que o Gustavo usa> (também: "<outro jeito de ele chamar>")
Para quê: <o que a pessoa quer conseguir>
Onde: <tela, menu ou rota de entrada>
Passos: 1. … 2. … 3. …
Resultado: <o que a pessoa vê ou recebe>
Se der errado: <mensagem ou comportamento esperado>
Roteiro: <comando que refaz os passos e confere o resultado> (script em <caminho>)
CA: <rodada e CA que criaram ou mudaram a funcionalidade>
```
