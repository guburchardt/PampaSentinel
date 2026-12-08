---
version: alpha
name: PampaSentinel
description: "Painel institucional de monitoramento de risco: superfícies brancas, tinta grafite, cantos retos e linhas finas no lugar de sombra, herdados do Carbon Design System da IBM. A cor de ação é verde, no lugar do azul da IBM. As cores da bandeira do Rio Grande do Sul aparecem juntas só numa faixa fina no topo. A severidade dos alertas tem escala própria de três níveis e nunca depende só da cor. A tipografia é IBM Plex Sans, com Plex Mono para códigos e medições."

colors:
  primary: "#007A2E"
  on-primary: "#ffffff"
  primary-hover: "#006326"
  primary-pressed: "#004D1D"
  primary-text: "#006326"
  primary-subtle: "#DEF5E5"
  flag-green: "#009B3A"
  flag-red: "#D52B1E"
  flag-yellow: "#FFD400"
  on-flag-yellow: "#161616"
  ink: "#161616"
  ink-muted: "#525252"
  ink-subtle: "#8c8c8c"
  canvas: "#ffffff"
  surface-1: "#f4f4f4"
  surface-2: "#e0e0e0"
  inverse-canvas: "#161616"
  inverse-surface-1: "#262626"
  inverse-ink: "#ffffff"
  inverse-ink-muted: "#c6c6c6"
  hairline: "#e0e0e0"
  hairline-strong: "#161616"
  semantic-success: "#007A2E"
  semantic-warning: "#F1C21B"
  semantic-error: "#da1e28"
  semantic-info: "#0f62fe"
  severity-1: "#F1C21B"
  on-severity-1: "#161616"
  severity-2: "#FF832B"
  on-severity-2: "#161616"
  severity-3: "#A2191F"
  on-severity-3: "#ffffff"

typography:
  headline:
    fontFamily: IBM Plex Sans
    fontSize: 32px
    fontWeight: 400
    lineHeight: 1.25
    letterSpacing: 0
  page-title:
    fontFamily: IBM Plex Sans
    fontSize: 24px
    fontWeight: 400
    lineHeight: 1.33
    letterSpacing: 0
  section-title:
    fontFamily: IBM Plex Sans
    fontSize: 20px
    fontWeight: 400
    lineHeight: 1.40
    letterSpacing: 0
  body:
    fontFamily: IBM Plex Sans
    fontSize: 16px
    fontWeight: 400
    lineHeight: 1.50
    letterSpacing: 0.16px
  body-sm:
    fontFamily: IBM Plex Sans
    fontSize: 14px
    fontWeight: 400
    lineHeight: 1.29
    letterSpacing: 0.16px
  body-emphasis:
    fontFamily: IBM Plex Sans
    fontSize: 14px
    fontWeight: 600
    lineHeight: 1.29
    letterSpacing: 0.16px
  caption:
    fontFamily: IBM Plex Sans
    fontSize: 12px
    fontWeight: 400
    lineHeight: 1.33
    letterSpacing: 0.32px
  button:
    fontFamily: IBM Plex Sans
    fontSize: 14px
    fontWeight: 400
    lineHeight: 1.29
    letterSpacing: 0.16px
  data:
    fontFamily: IBM Plex Mono
    fontSize: 14px
    fontWeight: 400
    lineHeight: 1.29
    letterSpacing: 0
  metric:
    fontFamily: IBM Plex Sans
    fontSize: 42px
    fontWeight: 300
    lineHeight: 1.20
    letterSpacing: 0

rounded:
  none: 0px
  xs: 2px
  sm: 4px
  pill: 9999px

spacing:
  xxs: 4px
  xs: 8px
  sm: 12px
  md: 16px
  lg: 24px
  xl: 32px
  xxl: 48px

components:
  flag-stripe:
    height: 4px
  top-bar:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.ink}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.none}"
    height: 48px
  side-nav:
    backgroundColor: "{colors.surface-1}"
    textColor: "{colors.ink-muted}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.none}"
    width: 256px
  side-nav-item-selected:
    backgroundColor: "{colors.surface-2}"
    textColor: "{colors.ink}"
    typography: "{typography.body-emphasis}"
    rounded: "{rounded.none}"
  tab:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.ink-muted}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.none}"
    padding: 12px 16px
  tab-selected:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.ink}"
    typography: "{typography.body-emphasis}"
    rounded: "{rounded.none}"
    padding: 12px 16px
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    typography: "{typography.button}"
    rounded: "{rounded.none}"
    padding: 12px 16px
  button-primary-hover:
    backgroundColor: "{colors.primary-hover}"
    textColor: "{colors.on-primary}"
    typography: "{typography.button}"
    rounded: "{rounded.none}"
  button-primary-pressed:
    backgroundColor: "{colors.primary-pressed}"
    textColor: "{colors.on-primary}"
    typography: "{typography.button}"
    rounded: "{rounded.none}"
  button-secondary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.inverse-ink}"
    typography: "{typography.button}"
    rounded: "{rounded.none}"
    padding: 12px 16px
  button-tertiary:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.primary-text}"
    typography: "{typography.button}"
    rounded: "{rounded.none}"
    padding: 12px 16px
  button-ghost:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.primary-text}"
    typography: "{typography.button}"
    rounded: "{rounded.none}"
    padding: 12px 16px
  button-danger:
    backgroundColor: "{colors.semantic-error}"
    textColor: "{colors.on-primary}"
    typography: "{typography.button}"
    rounded: "{rounded.none}"
    padding: 12px 16px
  card:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.ink}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.none}"
    padding: 16px
  metric-card:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.ink}"
    typography: "{typography.metric}"
    rounded: "{rounded.none}"
    padding: 16px
  alert-card:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.ink}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.none}"
    padding: 12px 16px
  text-input:
    backgroundColor: "{colors.surface-1}"
    textColor: "{colors.ink}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.none}"
    padding: 11px 16px
  text-input-focused:
    backgroundColor: "{colors.surface-1}"
    textColor: "{colors.ink}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.none}"
    padding: 11px 16px
  text-input-error:
    backgroundColor: "{colors.surface-1}"
    textColor: "{colors.ink}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.none}"
    padding: 11px 16px
  filter-bar:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.ink}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.none}"
    padding: 12px 16px
  table-header:
    backgroundColor: "{colors.surface-1}"
    textColor: "{colors.ink}"
    typography: "{typography.body-emphasis}"
    rounded: "{rounded.none}"
    height: 40px
  table-row:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.ink}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.none}"
    height: 32px
  status-badge:
    backgroundColor: "{colors.surface-1}"
    textColor: "{colors.ink}"
    typography: "{typography.caption}"
    rounded: "{rounded.xs}"
    padding: 2px 8px
  severity-badge-1:
    backgroundColor: "{colors.severity-1}"
    textColor: "{colors.on-severity-1}"
    typography: "{typography.caption}"
    rounded: "{rounded.xs}"
    padding: 2px 8px
  severity-badge-2:
    backgroundColor: "{colors.severity-2}"
    textColor: "{colors.on-severity-2}"
    typography: "{typography.caption}"
    rounded: "{rounded.xs}"
    padding: 2px 8px
  severity-badge-3:
    backgroundColor: "{colors.severity-3}"
    textColor: "{colors.on-severity-3}"
    typography: "{typography.caption}"
    rounded: "{rounded.xs}"
    padding: 2px 8px
  chat-panel:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.ink}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.none}"
    width: 400px
  chat-message-user:
    backgroundColor: "{colors.surface-1}"
    textColor: "{colors.ink}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.none}"
    padding: 12px 16px
---

## Overview

O PampaSentinel é um painel de monitoramento de risco para a defesa civil do Rio Grande do Sul. O visual parte do
`DESIGN.md` da IBM, uma aplicação do Carbon Design System: fundo branco `{colors.canvas}`, cinza claro
`{colors.surface-1}` para elevação, tinta grafite `{colors.ink}` e cantos retos em tudo.

Origem: `design-md/ibm/DESIGN.md` do repositório VoltAgent/awesome-design-md (MIT), extraído do site público da IBM;
este arquivo é uma adaptação e não reivindica a identidade visual da IBM.

O que foi mantido da base: superfícies, tinta, cinzas, IBM Plex Sans, escala de raios, linhas finas no lugar de sombra
e o tratamento de foco.

O que mudou:
- **A cor de ação é verde**, no lugar do azul da IBM.
- **As cores da bandeira** (verde, vermelho e amarelo) aparecem juntas só numa faixa fina no topo da página.
- **A severidade de alerta** tem escala própria de três níveis, sempre com rótulo e ícone.
- **Os componentes de aplicação** que a base não documenta (tabela densa, badge, app shell, filtros, chat) estão
  definidos aqui.
- **A escala de display de marketing** (60 e 76 px) saiu: este produto é uma aplicação, não uma página de divulgação.

**Características principais**
- Cantos retos (`{rounded.none}`) em botão, cartão, campo e contêiner.
- Uma cor de ação. Verde marca ação primária, link, foco e seleção.
- Hierarquia por linha fina de 1 px e por troca de superfície, nunca por sombra.
- Densidade alta: o operador precisa ver muita informação de uma vez.
- Cor nunca é o único canal de informação. Severidade e status sempre têm texto, e severidade também tem ícone.

## Colors

Todos os contrastes desta seção foram **calculados** em 2026-12-08 pela fórmula de luminância relativa do WCAG 2.x,
com um script Python. Não houve teste em navegador nem com leitor de tela.

### Brand & Accent

- **Verde de ação** (`{colors.primary}`, #007A2E): preenchimento do botão primário, sublinhado da aba selecionada e
  anel de foco. Texto branco sobre ele: 5,49:1.
- **Verde de texto** (`{colors.primary-text}`, #006326): links e texto de botão terciário e fantasma. Sobre branco:
  7,47:1. Sobre `{colors.surface-1}`: 6,79:1.
- **Verde hover** (`{colors.primary-hover}`, #006326) e **verde pressionado** (`{colors.primary-pressed}`, #004D1D):
  estados do botão primário. Texto branco: 7,47:1 e 10,10:1.
- **Verde sutil** (`{colors.primary-subtle}`, #DEF5E5): fundo de linha selecionada e de destaque de sucesso. Tinta
  sobre ele: 15,77:1.

### Bandeira

As três cores abaixo são as da bandeira do RS. Os valores hexadecimais são aproximações de trabalho, **sem fonte
oficial**.

- **Verde da bandeira** (`{colors.flag-green}`, #009B3A): faixa do cabeçalho, ícones e bordas. Não serve para texto
  nem como fundo de texto branco: branco sobre ele dá 3,65:1, abaixo de 4,5:1. Como elemento gráfico sobre branco,
  3,65:1 atende ao mínimo de 3:1.
- **Vermelho da bandeira** (`{colors.flag-red}`, #D52B1E): **só na faixa do cabeçalho**. É quase igual ao vermelho de
  erro (#da1e28), e por isso não entra em nenhum outro lugar.
- **Amarelo da bandeira** (`{colors.flag-yellow}`, #FFD400): faixa do cabeçalho e preenchimento de destaque, sempre
  com texto `{colors.on-flag-yellow}` (12,64:1). Nunca como cor de texto: sobre branco dá 1,43:1.

### Surface

- **Canvas** (`{colors.canvas}`): fundo padrão.
- **Surface 1** (`{colors.surface-1}`, #f4f4f4): campos, barra lateral, cabeçalho de tabela, linha em hover.
- **Surface 2** (`{colors.surface-2}`, #e0e0e0): campo desabilitado, item selecionado da barra lateral.
- **Hairline** (`{colors.hairline}`): borda de 1 px em cartões, campos e divisores.
- **Hairline forte** (`{colors.hairline-strong}`): sublinhado de 1 px em campo focado.
- **Canvas inverso** (`{colors.inverse-canvas}`): reservado para dicas flutuantes e para uma eventual barra de
  ambiente. A página não tem rodapé escuro.

### Text

- **Tinta** (`{colors.ink}`, #161616): títulos e corpo. Sobre branco: 18,10:1.
- **Tinta suave** (`{colors.ink-muted}`, #525252): texto secundário e metadados. Sobre branco: 7,81:1. Sobre
  `{colors.surface-1}`: 7,10:1.
- **Tinta sutil** (`{colors.ink-subtle}`, #8c8c8c): só texto desabilitado e marcador de campo vazio. Sobre branco dá
  3,36:1, abaixo de 4,5:1, então não carrega informação que o usuário precise ler.

### Semantic

- **Sucesso** (`{colors.semantic-success}`, #007A2E): o mesmo verde de ação. Sempre com ícone de confirmação e texto,
  para não se confundir com um botão. Proposta a revisar: se a confusão aparecer em uso, trocar por outro matiz.
- **Aviso** (`{colors.semantic-warning}`, #F1C21B): preenchimento com tinta escura (10,75:1).
- **Erro** (`{colors.semantic-error}`, #da1e28): erro de formulário e botão destrutivo. Branco sobre ele e ele sobre
  branco: 5,00:1.
- **Informação** (`{colors.semantic-info}`, #0f62fe): o azul que era a cor de ação da base passa a ser só informação,
  para não competir com o verde. Sobre branco: 5,00:1.

### Severidade de alerta

Escala de três níveis, separada das cores semânticas e das cores da bandeira.

| Nível | Token | Cor | Texto sobre a cor | Contraste (calculado) |
|---|---|---|---|---|
| 1 | `{colors.severity-1}` | #F1C21B, amarelo | `{colors.on-severity-1}` #161616 | 10,75:1 |
| 2 | `{colors.severity-2}` | #FF832B, laranja | `{colors.on-severity-2}` #161616 | 7,35:1 |
| 3 | `{colors.severity-3}` | #A2191F, vermelho escuro | `{colors.on-severity-3}` #ffffff | 7,79:1 |

Regras:
- **Nunca só cor.** Todo indicador de severidade leva o rótulo do nível em texto e um ícone próprio por nível.
- O texto do nível 2 é escuro: branco sobre o laranja dá 2,46:1.
- O vermelho do nível 3 é mais escuro que o da bandeira e que o de erro, para os três não se confundirem.
- Os nomes dos níveis não estão definidos; são da SPEC da rodada de alertas, com a equipe de domínio.

## Typography

### Font Family

- **IBM Plex Sans**: toda a interface. Aberta (SIL Open Font License), disponível no Google Fonts. Alternativa:
  `Helvetica Neue, Arial, sans-serif`.
- **IBM Plex Mono**: códigos de estação, protocolos, coordenadas, medições em tabela e horários. Mesma licença.

As fontes são servidas pelo próprio sistema, não por CDN, porque o destino final é on-premises.

### Hierarchy

| Token | Tamanho | Peso | Altura de linha | Espaçamento | Uso |
|---|---|---|---|---|---|
| `{typography.headline}` | 32px | 400 | 1.25 | 0 | Tela de login e estados vazios |
| `{typography.page-title}` | 24px | 400 | 1.33 | 0 | Título da aba |
| `{typography.section-title}` | 20px | 400 | 1.40 | 0 | Título de seção e de cartão |
| `{typography.body}` | 16px | 400 | 1.50 | 0.16px | Texto corrido e respostas do chat |
| `{typography.body-sm}` | 14px | 400 | 1.29 | 0.16px | Padrão da interface: tabela, formulário, navegação |
| `{typography.body-emphasis}` | 14px | 600 | 1.29 | 0.16px | Aba selecionada, cabeçalho de tabela, ênfase |
| `{typography.caption}` | 12px | 400 | 1.33 | 0.32px | Badge, legenda de gráfico, metadado |
| `{typography.button}` | 14px | 400 | 1.29 | 0.16px | Rótulo de botão |
| `{typography.data}` | 14px | 400 | 1.29 | 0 | Códigos e números em Plex Mono |
| `{typography.metric}` | 42px | 300 | 1.20 | 0 | Número grande de um cartão de métrica |

### Principles

- O padrão da aplicação é 14 px, não 16 px. A densidade vem daí.
- O peso 300 da base fica só no número grande do cartão de métrica.
- Manter o `letter-spacing: 0.16px` nos tamanhos de corpo.
- Números em colunas usam algarismos tabulares e alinham à direita.
- Rótulos em caixa de frase, sem caixa alta espaçada.

## Layout

### Spacing System

- **Unidade base**: 4 px.
- **Tokens**: `{spacing.xxs}` 4px, `{spacing.xs}` 8px, `{spacing.sm}` 12px, `{spacing.md}` 16px, `{spacing.lg}` 24px,
  `{spacing.xl}` 32px, `{spacing.xxl}` 48px.
- Cartão: 16 px de respiro interno. Botão: 12 px por 16 px. Campo: 11 px por 16 px.

### App shell

De cima para baixo e da esquerda para a direita:

1. **Faixa tricolor** (`flag-stripe`): 4 px de altura, largura total, três bandas na ordem da bandeira: verde,
   vermelho, amarelo. É o único lugar onde as três cores aparecem juntas.
2. **Barra superior** (`top-bar`): 48 px, fundo branco, linha fina embaixo. Nome do sistema à esquerda; à direita,
   organização do usuário, botão do chat e menu do usuário.
3. **Barra lateral** (`side-nav`): 256 px, fundo `{colors.surface-1}`, uma entrada por aba. Recolhe para 48 px, só com
   ícones.
4. **Área de conteúdo**: título da aba, barra de filtros, e depois o conteúdo em grade.
5. **Painel de chat** (`chat-panel`): 400 px à direita, recolhível, com linha fina à esquerda.

As abas do produto são entradas da barra lateral. Abas horizontais (`tab`) servem para sub-visões dentro de uma aba,
por exemplo "Mapa" e "Tabela".

### Grid & Container

- Grade de 16 colunas no conteúdo, com calha de 16 px.
- O conteúdo ocupa toda a largura disponível entre a barra lateral e o chat. Não há largura máxima centralizada.
- Cartões de métrica: 4 por linha no desktop. Mapa e tabela principal: largura total.

### Whitespace Philosophy

O espaço em branco vem do alinhamento na grade de 4 px, não de vãos grandes. Seções se separam por linha fina ou por
troca de superfície.

## Elevation & Depth

| Nível | Tratamento | Uso |
|---|---|---|
| 0 (plano) | Sem sombra e sem borda | Texto e conteúdo sobre o canvas |
| 1 (linha fina) | Borda de 1 px `{colors.hairline}` | Cartões, campos, tabela, painel de chat |
| 2 (superfície) | Fundo `{colors.surface-1}` | Barra lateral, cabeçalho de tabela, linha em hover |
| 3 (foco) | Contorno de 2 px `{colors.primary}` | Qualquer elemento focado pelo teclado |
| 4 (flutuante) | Borda de 1 px `{colors.hairline}` e sombra curta | Só menu suspenso, dica e diálogo |

O foco em campo de texto troca a linha de baixo por um sublinhado de 2 px `{colors.primary}`. O verde de ação sobre
branco dá 5,49:1, acima dos 3:1 pedidos para indicador de foco.

## Shapes

### Border Radius Scale

| Token | Valor | Uso |
|---|---|---|
| `{rounded.none}` | 0px | Padrão: botão, cartão, campo, contêiner |
| `{rounded.xs}` | 2px | Badge de status e de severidade |
| `{rounded.sm}` | 4px | Menu suspenso e dica |
| `{rounded.pill}` | 9999px | Só contador numérico em ícone |

### Mapa e gráficos

- O mapa é um componente próprio (MapLibre) e ocupa um contêiner reto, com linha fina.
- A base cartográfica é clara e de baixa saturação, para os dados aparecerem por cima.
- Camadas de severidade usam os tokens `severity-*`. Série de dados em gráfico usa uma paleta categórica separada, a
  definir na rodada dos painéis, que não reutilize os tokens de severidade.
- Estação no mapa: forma além de cor (por exemplo, forma diferente para estação fora do ar).

## Components

### Buttons

**`button-primary`**: verde sólido, uma ação principal por tela.
- Fundo `{colors.primary}`, texto `{colors.on-primary}`, cantos retos, 12 px por 16 px. Hover em
  `{colors.primary-hover}`, pressionado em `{colors.primary-pressed}`.

**`button-secondary`**: grafite sólido. Fundo `{colors.ink}`, texto `{colors.inverse-ink}`.

**`button-tertiary`**: branco com borda de 1 px e texto `{colors.primary-text}`.

**`button-ghost`**: só texto `{colors.primary-text}`, sem fundo até o hover.

**`button-danger`**: ação destrutiva. Fundo `{colors.semantic-error}`, texto branco.

### Cards & Containers

**`card`**: contêiner padrão. Fundo branco, linha fina, cantos retos, 16 px.

**`metric-card`**: um número grande em `{typography.metric}`, rótulo em `{typography.caption}` acima, e a variação ou o
horário da leitura abaixo.

**`alert-card`**: um alerta na lista.
- Barra vertical de 4 px à esquerda na cor do nível.
- Primeira linha: `severity-badge` (ícone e rótulo), município e horário em `{typography.data}`.
- Segunda linha: descrição em `{typography.body-sm}`.
- Alerta encerrado: mesma estrutura, texto em `{colors.ink-muted}`, sem a barra colorida.

### Status e severidade

**`status-badge`**: estado de um item (estação operante, fonte atrasada, alerta encerrado).
- Fundo `{colors.surface-1}`, texto `{colors.ink}`, 12 px, canto de 2 px. Um ponto de 8 px à esquerda leva a cor
  semântica; o texto diz o estado.

**`severity-badge-1`**, **`-2`**, **`-3`**: nível de um alerta. Fundo na cor do nível, texto conforme a tabela de
severidade, ícone próprio por nível à esquerda do rótulo.

### Tabela densa

**`table-header`** e **`table-row`**
- Cabeçalho de 40 px em `{colors.surface-1}`, texto `{typography.body-emphasis}`, fixo ao rolar.
- Linha de 32 px, linha fina embaixo, sem zebra. Hover em `{colors.surface-1}`; linha selecionada em
  `{colors.primary-subtle}`.
- Números à direita, em `{typography.data}`. Texto à esquerda.
- Ordenação pelo cabeçalho, com indicador de direção. Paginação embaixo, à direita.
- Estado vazio e estado de erro dentro da própria área da tabela, com texto que diga o que fazer.

### Inputs & Forms

**`text-input`**, **`text-input-focused`**, **`text-input-error`**
- Fundo `{colors.surface-1}`, cantos retos, linha de 1 px embaixo. Rótulo acima do campo, em `{typography.caption}`.
- Foco: sublinhado de 2 px `{colors.primary}`.
- Erro: sublinhado de 2 px `{colors.semantic-error}`, ícone de erro e mensagem abaixo do campo.

**`filter-bar`**: filtros de uma aba, numa linha acima do conteúdo.
- Campos compactos lado a lado (município, período, variável, fonte), botão primário "Aplicar" e botão fantasma
  "Limpar" à direita.
- Filtros ativos aparecem como etiquetas removíveis abaixo da barra.
- Em tela estreita, a barra recolhe atrás de um botão "Filtros".

### Tabs

**`tab`** e **`tab-selected`**: sub-visões dentro de uma aba.
- Padrão: texto `{colors.ink-muted}`, linha fina embaixo.
- Selecionada: texto `{colors.ink}` em `{typography.body-emphasis}` e sublinhado de 2 px `{colors.primary}`.

### Navigation

**`top-bar`** e **`side-nav`**: ver "App shell". O item selecionado da barra lateral (`side-nav-item-selected`) tem
fundo `{colors.surface-2}`, texto `{colors.ink}` e uma barra vertical de 4 px `{colors.primary}` à esquerda.

### Painel de chat

**`chat-panel`**: painel lateral direito, um só para o sistema, com a conversa e o contexto da aba aberta.
- Cabeçalho com o nome da aba em contexto e o botão de recolher.
- Mensagem do usuário (`chat-message-user`): bloco em `{colors.surface-1}`, alinhado à direita.
- Resposta do assistente: direto sobre o canvas, sem balão. É onde entram os componentes gerados pelo OpenUI.
- Campo de entrada fixo embaixo, com o botão primário de enviar.
- Toda resposta baseada em dado ou documento mostra a fonte em `{typography.caption}`.

### Componentes gerados pelo OpenUI

As respostas do chat são componentes do OpenUI (`@openuidev/react-ui`) e componentes próprios registrados na
biblioteca do projeto. Eles devem herdar os tokens deste arquivo: mesma fonte, cantos retos, linhas finas e verde de
ação.

**Não verificado:** o mecanismo de tema do OpenUI. Os READMEs lidos em 2026-12-08 citam um `ThemeProvider` e uma folha
de estilos importada (`@openuidev/react-ui/styles/index.css`), mas não dizem se cores, fontes e raios podem ser
sobrescritos por variável CSS. A rodada do chat precisa conferir isso antes de prometer fidelidade visual. Os
componentes próprios (mapa, cartão de alerta) usam os tokens diretamente.

## Do's and Don'ts

### Do

- Use `{rounded.none}` em botão, cartão, campo e contêiner.
- Reserve o verde de ação para ação primária, link, foco e seleção.
- Acompanhe toda severidade com rótulo e ícone, e todo status com texto.
- Use `{colors.primary-text}` para texto verde e `{colors.primary}` para preenchimento.
- Separe por linha fina e por troca de superfície.
- Ponha códigos, coordenadas e medições em Plex Mono.

### Don't

- Não use o vermelho da bandeira fora da faixa do cabeçalho.
- Não use o amarelo da bandeira como cor de texto.
- Não ponha texto branco sobre o verde da bandeira (#009B3A).
- Não use os tokens de severidade para decorar nem para série de gráfico.
- Não arredonde botão, cartão ou campo, e não use sombra fora de elemento flutuante.
- Não crie uma segunda cor de ação.
- Não use `{colors.ink-subtle}` para texto que precise ser lido.

## Responsive Behavior

### Breakpoints

| Nome | Largura | Mudanças |
|---|---|---|
| Max | 1584px | Chat e barra lateral abertos ao mesmo tempo |
| Desktop | 1056px | Barra lateral recolhida em ícones quando o chat está aberto |
| Tablet | 672px | Barra lateral vira menu; chat abre sobre o conteúdo; cartões de métrica 2 por linha |
| Mobile | 320px | Coluna única; tabela vira lista de cartões |

O alvo principal é o desktop de sala de operação. Tablet e celular precisam funcionar para consulta, não para operação
completa.

### Touch Targets

- Mínimo de 48 px em tela de toque para botão, campo e item de navegação.
- A linha de tabela de 32 px vale só para ponteiro; em toque, 48 px.

### Collapsing Strategy

- **Barra lateral**: 256 px, depois 48 px, depois menu sobreposto abaixo de 672 px.
- **Painel de chat**: lateral fixo, depois sobreposto ao conteúdo abaixo de 1056 px.
- **Barra de filtros**: recolhe atrás de um botão abaixo de 672 px.
- **Faixa tricolor**: sempre visível, sempre com 4 px.

## Iteration Guide

1. Trabalhe em um componente por vez e cite-o pelo nome do token em `components:`.
2. O texto padrão da interface é `{typography.body-sm}`; mantenha o `letter-spacing: 0.16px`.
3. Ao criar uma seção, decida se ela fica no canvas ou em `{colors.surface-1}`.
4. Par de cor novo só entra com o contraste calculado e registrado aqui.
5. Variante nova entra como componente separado (`button-primary-pressed`, `text-input-error`).
6. O formato deste arquivo segue o da base. O lint `npx @google/design.md lint DESIGN.md`, citado na base, **não foi
   executado** aqui.

## Known Gaps

- **Tema do OpenUI:** não verificado (ver "Componentes gerados pelo OpenUI").
- **Contraste:** calculado por fórmula; sem teste em navegador, sem teste com daltonismo simulado e sem leitor de
  tela.
- **Cores da bandeira:** valores hexadecimais sem fonte oficial.
- **Nomes dos níveis de severidade e ícones:** não definidos.
- **Paleta categórica dos gráficos:** não definida.
- **Tema escuro:** fora do escopo; a base também não o documenta.
- **Componentes de aplicação** (tabela, badge, app shell, filtros, chat): escritos para este projeto no espírito do
  Carbon, não extraídos da documentação do Carbon.
- **Decisão a revisar:** sucesso usa o mesmo verde da ação.
