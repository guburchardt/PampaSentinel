import { expect, test } from '@playwright/test'

import {
  ABAS,
  abas,
  campoDeSenha,
  entrar,
  enviarSenha,
  KEYCLOAK,
  OIDC,
  pedidos,
} from './apoio.ts'

test('sem sessão vai ao Keycloak com PKCE S256, e o login abre as 6 abas', async ({
  page,
}, info) => {
  const autorizacao = page.waitForRequest((pedido) => pedido.url().startsWith(`${OIDC}/auth?`))
  await page.goto('/')

  const consulta = new URL((await autorizacao).url()).searchParams
  expect(consulta.get('response_type')).toBe('code')
  expect(consulta.get('code_challenge_method')).toBe('S256')
  expect(consulta.get('code_challenge')).toHaveLength(43)
  expect(consulta.get('redirect_uri')).toBe('http://localhost:5173/callback')
  await expect(page.locator('html')).toHaveAttribute('lang', 'pt-BR')

  await enviarSenha(page)

  await expect(abas(page)).toHaveText(ABAS)
  await expect(page).toHaveURL('/visao-geral')
  await expect(page.locator('html')).toHaveAttribute('lang', 'pt-BR')
  await page.screenshot({ path: info.outputPath('app-shell.png') })
})

test('o cabeçalho mostra o nome que a API devolve (P-1)', { tag: '@api' }, async ({ page }) => {
  const resposta = page.waitForResponse((r) => r.url().endsWith('/api/me'))
  await entrar(page)

  expect((await resposta).status()).toBe(200)
  // Nome do usuário de dev no realm (firstName e lastName).
  await expect(page.getByRole('banner')).toContainText('Operador Dev')
})

test('nenhum token em localStorage, sessionStorage nem cookie do app', async ({
  page,
  context,
}) => {
  await entrar(page)

  // Só os nomes: a mensagem de uma falha não pode carregar o token.
  const guardados = await page.evaluate(() =>
    [localStorage, sessionStorage].flatMap((guarda) =>
      Object.entries(guarda)
        .filter(([, valor]) => String(valor).includes('eyJ'))
        .map(([chave]) => chave),
    ),
  )
  expect(guardados).toEqual([])

  // Cookie com caminho em /realms/ é a sessão do próprio Keycloak (Q-CA6-3).
  const doApp = (await context.cookies()).filter(({ path }) => !path.startsWith('/realms/'))
  const comToken = doApp.filter(({ value }) => value.includes('eyJ')).map(({ name }) => name)
  expect(comToken).toEqual([])
})

test('F5 com a sessão aberta volta à mesma aba sem pedir senha (P-2)', async ({ page }) => {
  await entrar(page, '/alertas')
  const autorizacoes = pedidos(page, '/openid-connect/auth')

  await page.reload()

  await expect(abas(page)).toHaveText(ABAS, { timeout: 5000 })
  await expect(page).toHaveURL('/alertas')
  await expect(page.getByRole('tab', { selected: true })).toHaveText('Alertas')
  // O token estava só em memória: voltar exigiu passar pelo Keycloak.
  expect(autorizacoes).toHaveLength(1)
})

test('Sair encerra a sessão no Keycloak e pede a senha outra vez (P-3)', async ({ page }) => {
  await entrar(page)
  const saida = page.waitForRequest((pedido) => pedido.url().startsWith(`${OIDC}/logout?`))

  await page.getByRole('button', { name: 'Sair' }).click()

  const consulta = new URL((await saida).url()).searchParams
  expect(consulta.has('id_token_hint')).toBe(true)
  expect(consulta.get('post_logout_redirect_uri')).toBe('http://localhost:5173/')
  await expect(campoDeSenha(page)).toBeVisible()
  await page.goto('/')
  await expect(campoDeSenha(page)).toBeVisible()
  await expect(abas(page)).toHaveCount(0)
})

test('Voltar depois de Sair não mostra o app', async ({ page }) => {
  await entrar(page, '/alertas')
  await page.getByRole('button', { name: 'Sair' }).click()
  await expect(campoDeSenha(page)).toBeVisible()

  await page.goBack()

  await page.waitForLoadState('networkidle')
  await expect(campoDeSenha(page)).toBeVisible()
  await expect(abas(page)).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Sair' })).toHaveCount(0)
})

test('senha errada fica no Keycloak, em pt-BR e no tema do app (P-4, CA-10)', async ({ page }) => {
  const chamadasDaApi = pedidos(page, '/api/me')
  await page.goto('/')

  // Uma só por execução: o realm tem proteção de força bruta.
  await enviarSenha(page, 'senha-errada-do-e2e')

  await expect(
    page.getByText('Nome de usuário ou senha inválidos. Depois de 5 tentativas erradas, o acesso fica bloqueado por alguns minutos.'),
  ).toBeVisible()
  expect(new URL(page.url()).origin).toBe(KEYCLOAK)
  await expect(page.locator('html')).toHaveAttribute('lang', 'pt-BR')
  await expect(page.locator('#kc-header-wrapper')).toHaveText('PampaSentinel')
  await page.mouse.move(0, 0)
  await expect(page.locator('#kc-login')).toHaveCSS('background-color', 'rgb(0, 122, 46)')
  expect(chamadasDaApi).toEqual([])

  // O acerto em seguida zera a contagem de falhas.
  await enviarSenha(page)
  await expect(abas(page)).toHaveText(ABAS)
})

for (const caminho of ['/?code=abc&state=xyz', '/callback?code=abc&state=xyz']) {
  test(`callback forjado em ${caminho} não abre o app`, async ({ page }) => {
    const chamadasDaApi = pedidos(page, '/api/me')
    const autorizacoes = pedidos(page, '/openid-connect/auth')

    await page.goto(caminho)

    await expect(campoDeSenha(page)).toBeVisible()
    await expect(abas(page)).toHaveCount(0)
    expect(chamadasDaApi).toEqual([])
    expect(autorizacoes).toHaveLength(1)
  })
}

test('Tab chega à primeira aba e a seta leva à segunda, com foco visível', async ({ page }) => {
  await entrar(page)
  const primeira = abas(page).nth(0)
  const segunda = abas(page).nth(1)

  await expect(async () => {
    await page.keyboard.press('Tab')
    await expect(primeira).toBeFocused({ timeout: 100 })
  }).toPass({ timeout: 5000 })
  await page.keyboard.press('ArrowRight')

  await expect(segunda).toBeFocused()
  const foco = await segunda.evaluate((aba) => {
    const { outlineStyle, outlineWidth, boxShadow } = getComputedStyle(aba)
    return { outlineStyle, largura: parseFloat(outlineWidth), boxShadow }
  })
  const temContorno = foco.outlineStyle !== 'none' && foco.largura >= 2
  expect(temContorno || foco.boxShadow !== 'none', JSON.stringify(foco)).toBe(true)
})
