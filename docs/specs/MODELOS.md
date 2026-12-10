# Modelos das notas e arquivos do Maestri

Ponto de partida de cada rodada. No fechamento, o Maestro arquiva a rodada em `docs/specs/` e recomeça as notas a partir
daqui (`maestri note write`), nunca do conteúdo da rodada anterior. A primeira linha de cada bloco é o nome da nota:
mantenha-a, porque nota sem nome fixo segue a primeira linha. `docs/specs` é `docs/specs` (modo versionado) ou
`.maestri/specs` (modo local).

Ligações: SPEC → DECISÕES → RELATÓRIOS é a corrente dos recrutas (cada recruta ligado à SPEC). QUADRO, PARA_GUSTAVO e
PERGUNTAS DE PRODUTO ficam ligados só ao Maestro.

## SPEC (nota ligada a `docs/specs/SPEC.md`: mesmo conteúdo; nunca edite o arquivo direto)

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

Prova por exemplo: sim

## Critérios de aceite
- [ ] CA-1 — Dado …, quando …, então …
  - Exemplo E1 — <entrada> → <resultado observável, com os números quando se aplicarem> · Prova: API
  - Adversarial A1 — <situação de borda> → <resultado observável> · Prova: Tela
  - Artefato final: <arquivo ou tela que o usuário recebe> · conferido por: <como>

## Requisitos não funcionais
Performance, segurança, acessibilidade, compatibilidade, LGPD…

## Restrições e premissas
O que não foi confirmado: [PREMISSA].

## Riscos e perguntas em aberto
```

Em cada CA, numere os exemplos E1, E2 e os adversariais A1, A2. Use uma linha por condição verificável e escolha o nível que alcança seu resultado. O Revisor confere os níveis antes do Gate 1. Na rodada curta, o cartão aprovado traz a mesma linha de formato, o CA e seu exemplo único.
- **API** exercita o serviço real e, quando a regra lê ou grava dados, o banco de teste real.
- **Tela** exercita o widget ou componente e compara o texto completo ou o estado exibido no local indicado.
- **Aparelho** percorre o fluxo no emulador ou no navegador contra os serviços reais da versão integrada. Escreva o ponto na linha, por exemplo `· Prova: Aparelho (app)`. Agrupe os exemplos do mesmo CA e ponto em uma execução do roteiro, guardando as capturas de cada resultado. App e painel podem ser pontos distintos.
- **Físico** exige hardware real pelo comportamento de plataforma. O Maestro registra a ação humana em PARA_GUSTAVO.md e o QA distingue o resultado pendente da parte já comprovada.
- Para um CA já definido como inspeção de arquivo, configuração ou artefato, use **Inspeção** e identifique a fonte de comparação.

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

A faixa é a parte da entrega atribuída a um executor. A regra de domínio tem um módulo dono e pode ter vários consumidores. A abrangência da prova vem do CA. No limite de medicações, se o CA promete o aviso no app e no painel, o QA provoca a rejeição pelos dois clientes contra a API real no branch integrado e confere a mensagem em ambos.

Regras: no máximo 3 em paralelo; carga parecida; floor só quando duas faixas mexem no mesmo app; dependência entre
faixas só pelo branch da rodada; em UI, o componente canônico sai primeiro.

## Plano de tarefas

Identifique as raízes Git da aplicação. Para cada CA compartilhado liste contribuições locais e pontos de observação integrados.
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

Status: Backlog → Em andamento → Verificação (QA e revisão em paralelo) → Pronto p/ Land → Concluído · Bloqueado

## CA aguardando integração
- <CA, condições já comprovadas na faixa e pontos pendentes da versão integrada>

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
No FIX, indique a causa, os IDs, a classe (produto, prova ou cobertura), o que mudou e o resultado observável por consumidor. A lacuna de prova segue ao QA. Cartão de correção: o arquivo se chama `<ID da tarefa de origem>-FIX<n>.md` (n é o ciclo da tarefa: 1, 2, 3, seja qual
for o achado). O gancho `barra-ciclo.sh` do kit nega o envio do quarto. Em FIX ou reverificação, mantenha Faixa e Lente aplicáveis. Se o nome não identifica a origem, cite o achado ou `Continua: <ID do cartão anterior>` no cabeçalho somente se for a mesma investigação.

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
Em projeto com Juiz, todas as faixas (incluindo baixa e curta) usam o mesmo cartão de verificação do QA para
`Prova: .maestri/entregas/PROVA-<faixa>.md, CA-…` e `Roteiro: .maestri/entregas/ROTEIRO-<faixa>.md`.

## PROVA (arquivo `.maestri/entregas/PROVA-<faixa>.md`, do QA; só em projeto com Juiz)

```markdown
PROVA <faixa> — QA — <data e hora> — commits <base>..<head>
Pasta: <Ground ou o caminho do floor, igual à Pasta do cartão>

## CA-1 — <título do CA>
Exemplo: <entrada> → <resultado esperado> (copiado da SPEC)
Teste: <arquivo>::<nome do teste ou seção do roteiro de conferência>
Comando: <comando ou passos que o Juiz pode repetir>
Vermelho: <saída na asserção esperada antes da implementação, com a versão; ou reprodução em cópia sem a regra>
Verde: <resultado observado na versão indicada e referência à evidência original>
Uso real: <roteiro ou comando e efeito observado> → <referência selada da captura, resposta ou artefato>
```
Use uma seção por CA. Na PROVA da faixa, associe somente as condições demonstradas nessa faixa ao esperado, ao procedimento,
ao observado e à evidência original. Identifique as condições nos próprios campos quando houver mais de uma.
Uma evidência pode servir a várias condições se o Juiz conseguir conferir cada uma nela.
Use a versão indicada no cabeçalho e identifique a versão do artefato ou da fonte quando for diferente.
Para um CA compartilhado, inclua antes de `Exemplo:` na seção do CA a linha `Aguardando integração: API | app | painel`,
usando todos os pontos do fluxo do plano. Nos campos usuais, registre o que a faixa demonstrou e na ENTREGA explicite
o que depende da integração. O Gate 3 libera a faixa com a parte local comprovada. O CA permanece aguardando integração.
Na PROVA-rodada.md, demonstre todas as condições da SPEC na versão integrada. Na seção do CA, substitua a pendência
por uma linha por ponto: `Observação integrada: app | mensagem exibida ao tentar adicionar | qa-local:<rodada>/<ID>/app.txt@<sha256>`.
Inclua o resultado realmente observado e um arquivo de evidência por linha; um mesmo arquivo pode servir a vários pontos.
Em cada seção da PROVA integrada, escreva uma linha por exemplo e por adversarial da fonte aprovada. Formato:
`Caso: E1 | Aparelho | app exibiu a mensagem de limite ao enviar | mobile/integration_test/limite.dart::limite no app | qa-local:<rodada>/<ID>/app.png@<sha256>`.
Use o nível da SPEC, a saída observada, o procedimento e o arquivo original. Em API, Tela e Aparelho, cite o procedimento como `arquivo::nome` de um teste da versão integrada ou roteiro externo selado que foi executado contra ela. Para Tela, a evidência mostra a asserção sobre o texto ou estado renderizado. Para Aparelho, guarde a captura PNG, JPEG ou WebP no depósito externo de OPERACAO.md. Preserve a conta e o dado do início ao fim do fluxo. Uma captura pode servir a vários exemplos quando mostra cada resultado. Uma linha Caso complementa as observações por ponto do CA compartilhado.
Para uma ação física ainda aberta use `Caso: A1 | Físico | pendente | passos no dispositivo | PARA_GUSTAVO.md` e um checkbox com o ID completo, por exemplo `CA-1/A1`. Só o Maestro escreve na lista. Uma seção inteiramente física pode conter só essas linhas. Registre o resultado e a evidência quando houver a verificação humana.
Na SPEC anterior, use E1… e A1… na ordem de cada lista, incluindo marcadores (1), (2), (a), (b). Em prosa com várias condições no mesmo item, detalhe-as na prova como E1.1, E1.2, etc. QA e Juiz conferem a divisão e os ajustes aprovados na SPEC. Preserve os cartões e pareceres já emitidos.
O Juiz confere cada critério, aproveita prova íntegra da mesma versão e repete o ponto que pode mudar a decisão. Registra lacuna, contradição, mudança de estado ou risco crítico e o que a execução revelou.
Para comportamento testável, cite o vermelho do mesmo teste na asserção esperada antes da implementação.
Se faltar esse registro, reproduza o vermelho em cópia sem a regra. Basta uma dessas evidências.
`Vermelho` e `Uso real` aceitam "não se aplica — <motivo>" nos demais casos, com justificativa avaliada pelo Juiz.
O `confere-prova.sh` do kit diz se falta campo, se o nome do teste está no arquivo citado e se o arquivo do uso real
existe. O teste é procurado na `Pasta:` da PROVA (teste que só existe no floor não está no Ground). "falhou",
"passou" e "conferido" não passam: vão o comando e a saída.

## CARTÃO DE JULGAMENTO (arquivo `.maestri/cartoes/rodada-julgamento.md` no Ground)

```markdown
JULGAMENTO DA RODADA | Role: Juiz
Pasta: <caminho absoluto da versão integrada>
Versão: <saída de confere-prova.sh --versao na Pasta>
Spec: <caminho relativo no Ground da SPEC aprovada ou do cartão aprovado da rodada curta>
CA: CA-1, CA-2
Prova: .maestri/entregas/PROVA-rodada.md
Entrega: .maestri/entregas/rodada-julgamento-Juiz.md
```
Quando o CA atravessar faixas, acrescente ao cartão uma linha com todos os pontos do plano:
`Integração CA-1: API | app | painel`. Use os mesmos nomes nas provas locais e na prova integrada.
Antes de despachar o cartão final, o Maestro roda `confere-prova.sh --pre-juiz <cartão de julgamento>` no Ground. Uma lacuna de evidência volta ao QA com o ID do caso. Uma divergência no comportamento volta ao executor. O verificador confere estrutura, referências e captura. QA e Juiz abrem a evidência para conferir o conteúdo.
Inclua todos os CA, inclusive na rodada curta (no cartão aprovado use uma linha `- CA-1 …` por critério).
A PROVA integrada usa o modelo de PROVA acima com Pasta e Versão iguais ao cartão. Referencie as provas das faixas
e registre o fluxo integrado e a regressão. O Juiz confere cada condição na versão identificada e registra os
hashes da SPEC, da PROVA e dos arquivos citados em Caso, Uso real, Observação integrada e Anexo no parecer. Antes e depois da conferência, use `confere-prova.sh --anexos <PROVA-rodada.md>`. Registre a saída em `ANEXOS SHA256: <hash>`. Em Uso real, delimite com crases um caminho com espaços. Para anexos citados em outros campos, registre uma linha `Anexo: <caminho>` na seção do CA. Um parecer anterior sem esse registro permanece histórico, com anexos sem atestado de integridade. O Maestro usa `confere-prova.sh --final <Ground> [pasta entregue]`.
O identificador cobre o conteúdo Git da aplicação, incluindo arquivos novos não ignorados, modos, links e conteúdo de repositórios Git aninhados que a árvore enumera. Dados,
configurações ignoradas e dependências externas relevantes ao cenário precisam ser identificados na PROVA.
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
ENTREGA de cartão de correção: na EVIDÊNCIA, abra um bloco `Achado: <ID>` por ID, com `Teste: <arquivo>::<nome>`, `Vermelho: <comando e saída
antes da correção>` e `Verde: <comando e saída depois>`; ou `Sem comportamento: <motivo>` quando a correção não muda
comportamento. O `confere-correcao.sh` do kit confere.

A reprodução externa em Teste usa a referência selada seguida de `::nome`. Quando consultar uma especialidade, indique na ENTREGA a skill, a evidência e o que ela acrescentou ou confirmou.

## Medição por tarefa no QUADRO

O Maestro mantém, junto à tarefa de origem, uma linha iniciada por `Medição da tarefa:` seguida por um objeto JSON. Registre o horário real com fuso no primeiro despacho. Atualize a mesma linha na decisão de aceite ou reprovação. Use um identificador estável e distinto para cada rodada. O estado `aceita` exige horário de aceite efetivo e referência à ENTREGA. A autoridade e o gate continuam os definidos no projeto.

Exemplo de formato (valores ilustrativos):
```text
Medição da tarefa: {"rodada":"2026-12-10-exemplo","id":"T-01","tipo":"correção","risco":"baixo","estado":"aberta","inicio":"2026-12-10T10:00:00-03:00"}
```
Para um caso histórico com fonte, marque `"fluxo":"anterior"`. Tarefas expostas às cinco ações usam `"fluxo":"cinco-acoes"` (padrão). Compare apenas o mesmo projeto, tipo e risco. Os estados são `aberta`, `reprovada` e `aceita`. No aceite, adicione `aceite` (mesmo formato de data) e `entrega` (caminho). Registre, quando conhecidos, `testes_novos`, `testes_melhorados`, `sondas_externas`, `repeticoes_sem_achado`, `pausa_humana_min` e `fila_min`. Em `defeitos`, use o ID da causa por etapa, por exemplo `{"QA":["QA-T01-1"]}`. Em `escapes` e `skills`, liste os IDs e os nomes pertinentes. Preencha zero somente se o valor foi conferido. Em `tokens`, informe por provedor apenas contadores atribuíveis à tarefa, por exemplo `{"Codex":{"novos":400,"cache":120,"fonte":"sessão exclusiva e intervalo conferidos na ENTREGA"}}`. Omita medidas indisponíveis. Na retomada ou após Land, atualize a mesma tarefa se descobrir um escape.

## MAPA (arquivo `docs/specs/MAPA.md`, ou `.maestri/specs/MAPA.md` em repo de time)

```markdown
# MAPA — funcionalidades nas palavras do usuário
Uma seção por funcionalidade. Escreve: o QA, após comprovar o CA local ou, para CA compartilhado, após provar o fluxo integrado e antes de fixar a versão do julgamento. Leem: Analista, QA e Juiz.

## F-01 — <o nome que o Gustavo usa> (também: "<outro jeito de ele chamar>")
Para quê: <o que a pessoa quer conseguir>
Onde: <tela, menu ou rota de entrada>
Passos: 1. … 2. … 3. …
Resultado: <o que a pessoa vê ou recebe>
Se der errado: <mensagem ou comportamento esperado>
Roteiro: <comando que refaz os passos e confere o resultado> (script em <caminho>)
CA: <rodada e CA que criaram ou mudaram a funcionalidade>
```
