# PERGUNTAS DE PRODUTO
Escrita: Maestro (pergunta) e Gustavo (resposta). Modo autônomo: o Maestro decide e o Gustavo revê depois.

## P-1 — Nome no cabeçalho do app shell (2026-12-08) · CA-6 · RESPONDIDA
Exemplo: usuária com name "Maria Souza" e preferred_username "maria.souza" vê "Maria Souza" no cabeçalho.
Opções: A) name, caindo para preferred_username se vazio B) preferred_username · Recomendação: A
Resposta: A — decidido pelo Maestro (modo autônomo)

## P-2 — F5 com sessão aberta (2026-12-08) · CA-6 · RESPONDIDA
Exemplo: logada, aperta F5 → volta ao app shell sem pedir senha em até 5 s (sessão SSO do Keycloak).
Opções: A) volta sem senha B) pede login de novo · Recomendação: A
Resposta: A — decidido pelo Maestro (modo autônomo)

## P-4 — Idioma da tela de login do Keycloak (2026-12-08) · R1-C2 · CA-6 · RESPONDIDA
Exemplo: senha errada na tela de login → hoje "Invalid username or password." (lang=en); com A, mensagem em português.
Opções: A) realm com pt-BR como idioma padrão e único B) manter inglês · Recomendação: A (o app é pt-BR)
Resposta: A — decidido pelo Maestro (modo autônomo)

## P-9 — Espera enquanto o serviço de login responde (2026-12-08) · REV-R1-B-4 · RESPONDIDA
Exemplo: Keycloak lento, abrir http://localhost:5173/alertas → hoje 10 s de página em branco; com A, em menos de 2 s
aparece o esqueleto do app (faixa e cabeçalho PampaSentinel) com "Conectando ao serviço de login…" (role=status) até
entrar ou cair na tela da P-5.
Opções: A) esqueleto com o texto acima B) manter · Recomendação: A
Resposta: A — decidido pelo Maestro (modo autônomo)

## P-8 — Aviso de bloqueio por senha errada (2026-12-08) · REV-R1-C-3 · RESPONDIDA
Exemplo: depois de 5 senhas erradas, a senha certa mostra hoje "Nome de usuário ou senha inválida." por 60 s (até 15
min nas reincidências), sem falar de bloqueio. Com A, toda falha de login mostra, igual para todos (sem revelar se a
conta está travada): "Nome de usuário ou senha inválidos. Depois de 5 tentativas erradas, o acesso fica bloqueado por
alguns minutos."
Opções: A) mensagem única com o aviso, no tema B) manter · Recomendação: A
Resposta: A — decidido pelo Maestro (modo autônomo)

## P-6 — Favicon (2026-12-08) · R1-B5 · RESPONDIDA
Exemplo: aba do navegador no app e no login → hoje 404 no app e o ícone do Keycloak no login; com A, o mesmo ícone
próprio nos dois.
Opções: A) ícone SVG simples do PampaSentinel (monograma no verde de ação do DESIGN.md), usado no app e no tema
B) manter · Recomendação: A
Resposta: A — decidido pelo Maestro (modo autônomo)

## P-7 — Voltar ao app nas telas de saída e erro do Keycloak (2026-12-08) · R1-B5 · RESPONDIDA
Exemplo: depois de Sair, a tela "Você saiu da sessão" → hoje sem link; com A, link "Voltar ao PampaSentinel" para
http://localhost:5173 (baseUrl do client), e o texto repetido some.
Opções: A) baseUrl no client e link de volta, sem texto repetido B) manter · Recomendação: A
Resposta: A — decidido pelo Maestro (modo autônomo)

## P-5 — Keycloak fora do ar ao abrir o app (2026-12-08) · R1-B3 · RESPONDIDA
Exemplo: Keycloak parado, abrir http://localhost:5173 → hoje página em branco; com A: "Não foi possível conectar ao
serviço de login." e botão "Tentar de novo", no visual do app.
Opções: A) tela de erro com o texto acima B) manter em branco · Recomendação: A
Resposta: A — decidido pelo Maestro (modo autônomo)

## P-3 — Sair encerra a sessão no Keycloak (2026-12-08) · CA-6 · RESPONDIDA
Exemplo: clica Sair → tela de login do Keycloak; F5 depois disso continua pedindo senha.
Opções: A) RP-initiated logout (encerra SSO) B) só limpa o token do app · Recomendação: A
Resposta: A — decidido pelo Maestro (modo autônomo)
