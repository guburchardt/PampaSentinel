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
Escrita: Maestro (com o Analista nos exemplos). O Gustavo trava a nota depois do Gate 1.
Feature: <projeto ou feature> · Status: RASCUNHO | APROVADA 🔒

## Objetivo
O problema e o resultado esperado, em 2 a 4 linhas.

## Usuários e contexto

## Escopo
- Dentro:
- Fora:

## Critérios de aceite
- [ ] CA-1 — Dado …, quando …, então …
  - Exemplos (aprovados pelo Gustavo): <entrada> → <resultado esperado, com números>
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
### [ESC-1] <o que> — categoria: <semântica|UI|contrato|…> — devia ter sido pego em: <gate> — por que não: <…> — mudança no kit: <…>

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

## CARTÃO DE VERIFICAÇÃO (arquivo `.maestri/cartoes/<ID>-verificacao.md`)

```markdown
VERIFICAÇÃO <ID> | Role: Revisor | QA | Segurança | Lente: … | Risco: …
Pasta: … | Commits: <base>..<head> | Ambiente: <banco e portas do verificador>
Ler: SPEC CA-… (com os exemplos); DECISÕES §…; D… do vault.
Não ler antes do veredito: a ENTREGA do executor, o QUADRO e o RELATÓRIOS.
Entrega: .maestri/entregas/<ID>-<Nome>.md e aviso ao Maestro.
```
Sem dica do que procurar, sem placar de outros verificadores e sem tirar os meios de provar.

## ENTREGA (arquivo `.maestri/entregas/<ID>-<Nome>.md`)

```markdown
ENTREGA <ID> — <Nome> — <data e hora>
STATUS: EM ANDAMENTO | CONCLUÍDO | BLOQUEADO | PRECISA DE DECISÃO
RESUMO:
ARQUIVOS/COMMITS:
EVIDÊNCIA:
NÃO VERIFICADO:
DECISÕES E RISCOS:
PRÓXIMO PASSO:
```
