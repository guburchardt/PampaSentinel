const { randomBytes } = require('node:crypto')
const { readFileSync, mkdirSync } = require('node:fs')
const { join } = require('node:path')
const { test, expect } = require('@playwright/test')

const APP = 'http://localhost:5173'
const KEYCLOAK = 'http://localhost:8190'
const REALM = `${KEYCLOAK}/realms/pampasentinel`
const OIDC = `${REALM}/protocol/openid-connect`
const METADADOS = `${REALM}/.well-known/openid-configuration`
const ADMIN = `${KEYCLOAK}/admin/realms/pampasentinel`
const SEM_LOGIN = 'Não foi possível conectar ao serviço de login.'
const ESPERA = 'Conectando ao serviço de login…'
const BLOQUEIO =
  'Nome de usuário ou senha inválidos. Depois de 5 tentativas erradas, o acesso fica bloqueado por alguns minutos.'
const ROTAS = ['visao-geral', 'alertas', 'meteorologia', 'hidrologia', 'ocorrencias', 'populacao']
const CAPTURAS = join(__dirname, '..', '.maestri', 'capturas', 'R1-B-PROVA')
mkdirSync(CAPTURAS, { recursive: true })

// Usuária própria do QA: não mexe na contagem nem nas sessões do usuário de dev. Apagada no fim.
const QA = { username: 'qa.maria.souza', senha: `Qa-${randomBytes(18).toString('base64url')}`, id: '' }

async function admin(metodo, caminho, corpo) {
  const token = await fetch(`${KEYCLOAK}/realms/master/protocol/openid-connect/token`, {
    method: 'POST',
    body: new URLSearchParams({
      grant_type: 'password',
      client_id: 'admin-cli',
      username: process.env.KEYCLOAK_ADMIN_USUARIO,
      password: process.env.KEYCLOAK_ADMIN_SENHA,
    }),
  }).then((r) => r.json())
  const resposta = await fetch(`${ADMIN}${caminho}`, {
    method: metodo,
    headers: { Authorization: `Bearer ${token.access_token}`, 'Content-Type': 'application/json' },
    body: corpo && JSON.stringify(corpo),
  })
  if (!resposta.ok) throw new Error(`admin ${metodo} ${caminho}: ${resposta.status}`)
  return resposta
}

const buscarQa = () =>
  admin('GET', `/users?exact=true&username=${QA.username}`).then((r) => r.json())

async function apagarQa() {
  for (const { id } of await buscarQa()) await admin('DELETE', `/users/${id}`)
}

test.beforeAll(async () => {
  await apagarQa()
  await admin('POST', '/users', {
    username: QA.username,
    firstName: 'Maria',
    lastName: 'Souza',
    email: 'qa.maria.souza@example.org',
    emailVerified: true,
    enabled: true,
    attributes: { organizacao_id: ['00000000-0000-4000-8000-000000000001'] },
    credentials: [{ type: 'password', value: QA.senha, temporary: false }],
  })
  QA.id = (await buscarQa())[0].id
})
test.afterAll(apagarQa)

const abas = (page) => page.getByRole('tab')
const campoDeSenha = (page) => page.locator('#kc-form-login #password')
const botaoSair = (page) => page.getByRole('button', { name: 'Sair' })

// A senha entra pelo DOM, num campo escondido, para não aparecer em relatório de falha.
async function enviarSenha(page, usuario = QA.username, senha = QA.senha) {
  await page.locator('#username').fill(usuario)
  await campoDeSenha(page).evaluate((campo, valor) => {
    campo.type = 'hidden'
    campo.value = valor
  }, senha)
  await page.locator('#kc-login').click()
}

async function entrar(page, caminho = '/') {
  await page.goto(caminho)
  await enviarSenha(page)
  await expect(abas(page)).toHaveCount(6)
}

function contar(page, prefixo) {
  const lista = []
  page.on('request', (p) => p.url().startsWith(prefixo) && lista.push(p.url()))
  return lista
}

const foto = (page, nome) => page.screenshot({ path: join(CAPTURAS, `${nome}.png`) })

/** Razão de contraste WCAG do texto contra o primeiro fundo opaco acima dele. */
const contraste = (alvo) =>
  alvo.evaluate((el) => {
    const rgba = (cor) => cor.match(/[\d.]+/g).map(Number)
    const luz = ([r, g, b]) =>
      [r, g, b]
        .map((v) => v / 255)
        .map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
        .reduce((soma, v, i) => soma + v * [0.2126, 0.7152, 0.0722][i], 0)
    let fundo = [255, 255, 255]
    for (let no = el; no; no = no.parentElement) {
      const cor = rgba(getComputedStyle(no).backgroundColor)
      if (cor.length < 4 || cor[3] === 1) {
        fundo = cor
        break
      }
    }
    const [a, b] = [luz(rgba(getComputedStyle(el).color)), luz(fundo)].sort((x, y) => y - x)
    return Math.round(((a + 0.05) / (b + 0.05)) * 100) / 100
  })

async function exigirContraste(page, rotulo, alvo) {
  const razao = await contraste(alvo)
  console.log(`  contraste ${rotulo}: ${razao}:1`)
  expect.soft(razao, rotulo).toBeGreaterThanOrEqual(4.5)
}

// ---------- P-1 ----------

test('P-1: usuária Maria Souza vê "Maria Souza", vindo do /api/me com Bearer', async ({ page }) => {
  const resposta = page.waitForResponse((r) => r.url().endsWith('/api/me') && r.request().method() === 'GET')
  await entrar(page)
  const r = await resposta
  expect(r.status()).toBe(200)
  expect(r.url()).toBe(`${process.env.VITE_API_URL}/api/me`)
  expect((await r.request().allHeaders()).authorization).toMatch(/^Bearer eyJ/)
  const corpo = await r.json()
  expect(corpo.nome).toBe('Maria Souza')
  expect(corpo.usuario).toBe(QA.username)
  await expect(page.locator('.top-bar-usuario')).toHaveText('Maria Souza')
  await exigirContraste(page, 'nome no cabeçalho', page.locator('.top-bar-usuario'))
  await exigirContraste(page, 'botão Sair', botaoSair(page))
  await exigirContraste(page, 'aba não selecionada', abas(page).nth(1))
  await exigirContraste(page, 'aba selecionada', abas(page).nth(0))
  await foto(page, 'p1-app-shell')
})

test('P-1: o cabeçalho segue o /api/me, não o token', async ({ page }) => {
  await page.route('**/api/me', (rota) =>
    rota.fulfill({
      status: 200,
      contentType: 'application/json',
      headers: { 'access-control-allow-origin': APP, 'access-control-allow-headers': 'authorization' },
      body: JSON.stringify({ nome: 'Nome Só Da API' }),
    }),
  )
  await entrar(page)
  await expect(page.locator('.top-bar-usuario')).toHaveText('Nome Só Da API')
  await expect(page.getByRole('banner')).not.toContainText('Maria')
})

test('P-1: API fora → app continua, sem nome, sem laço de login, e o Sair funciona', async ({ page }) => {
  const autorizacoes = contar(page, `${OIDC}/auth?`)
  await page.route('**/api/me', (rota) => rota.abort('connectionrefused'))
  await entrar(page)
  await page.waitForTimeout(2000)
  await expect(page.locator('.top-bar-usuario')).toHaveText('')
  expect(autorizacoes).toHaveLength(1)
  await botaoSair(page).click()
  await expect(campoDeSenha(page)).toBeVisible()
})

// ---------- P-2 ----------

test('P-2: F5 em cada uma das 6 abas volta à mesma aba, sem senha, em até 5 s', async ({ page }) => {
  await entrar(page)
  const tempos = []
  for (const rota of ROTAS) {
    await abas(page).nth(ROTAS.indexOf(rota)).click()
    await expect(page).toHaveURL(`/${rota}`)
    const volta = page.waitForResponse((r) => r.url() === `${OIDC}/token`)
    const inicio = Date.now()
    await page.reload()
    await volta
    await expect(abas(page)).toHaveCount(6, { timeout: 5000 })
    await expect(page).toHaveURL(`/${rota}`)
    tempos.push(`${rota}=${Date.now() - inicio}ms`)
    expect(Date.now() - inicio).toBeLessThanOrEqual(5000)
    await expect(page.locator('.top-bar-usuario')).toHaveText('Maria Souza')
    await expect(page.getByRole('alert')).toHaveCount(0)
  }
  console.log(`  F5: ${tempos.join(' ')}`)
  expect(page.url()).not.toMatch(/code=|state=|token=/)
})

test('P-2: durante o F5 com /token lento aparece o esqueleto, nunca em branco', async ({ page }) => {
  await entrar(page, '/alertas')
  await page.route(`${OIDC}/token`, async (rota) => {
    await new Promise((ok) => setTimeout(ok, 2500))
    await rota.continue()
  })
  await page.reload()
  await expect(page.getByRole('status')).toHaveText(ESPERA, { timeout: 2000 })
  await expect(page.getByText('PampaSentinel')).toBeVisible()
  await expect(abas(page)).toHaveCount(6)
  await expect(page).toHaveURL('/alertas')
})

test('adversarial: Voltar logo depois do login não deixa tela em branco nem erro do app', async ({ page }) => {
  await entrar(page, '/alertas')
  await page.goBack()
  await page.waitForTimeout(3000)
  const texto = (await page.locator('body').innerText()).replace(/\s+/g, ' ').trim()
  console.log(`  Voltar após login → ${new URL(page.url()).origin}${new URL(page.url()).pathname} :: ${texto.slice(0, 160)}`)
  await foto(page, 'voltar-apos-login')
  expect(texto).not.toBe('')
  expect(texto).not.toContain(SEM_LOGIN)
})

// ---------- P-3 ----------

test('P-3: Sair encerra a sessão no Keycloak; F5 e a outra janela pedem senha', async ({ page, context }) => {
  await admin('POST', `/users/${QA.id}/logout`)
  const sessoes = () => admin('GET', `/users/${QA.id}/sessions`).then((r) => r.json())
  await entrar(page)
  const outra = await context.newPage()
  await outra.goto('/alertas')
  await expect(abas(outra)).toHaveCount(6)
  expect(await sessoes()).toHaveLength(1)

  await botaoSair(page).click()

  await expect(campoDeSenha(page)).toBeVisible()
  expect(await sessoes()).toHaveLength(0)
  await page.reload()
  await expect(campoDeSenha(page)).toBeVisible()
  await outra.reload()
  await expect(campoDeSenha(outra)).toBeVisible()
  await expect(abas(outra)).toHaveCount(0)
})

test('nada de token em URL, storage, IndexedDB ou cookie, antes e depois do Sair', async ({ page, context }) => {
  const conferir = async (momento) => {
    const guardado = await page.evaluate(async () => ({
      storage: JSON.stringify([{ ...localStorage }, { ...sessionStorage }]).includes('eyJ'),
      bancos: (await indexedDB.databases()).map((b) => b.name),
      cookiesDoDocumento: document.cookie.includes('eyJ'),
    }))
    expect(guardado, momento).toEqual({ storage: false, bancos: [], cookiesDoDocumento: false })
    const fora = (await context.cookies()).filter((c) => !c.path.startsWith('/realms/') && c.value.includes('eyJ'))
    expect(fora.map((c) => c.name), momento).toEqual([])
    expect(page.url(), momento).not.toMatch(/access_token|id_token|refresh_token/)
  }
  await entrar(page)
  await conferir('logado')
  await botaoSair(page).click()
  await expect(campoDeSenha(page)).toBeVisible()
  await page.goto('/?code=abc')
  await expect(campoDeSenha(page)).toBeVisible()
  await page.route(`${OIDC}/auth?**`, (rota) => rota.abort('connectionrefused'))
  await page.goto('/').catch(() => {})
  await page.goto(`${APP}/favicon.svg`)
  await conferir('depois do Sair')
})

// ---------- P-5 / D27 ----------

const penduar = () => new Promise(() => {})
const comStatus = (status) => (rota) =>
  rota.fulfill({
    status,
    contentType: 'application/json',
    headers: { 'access-control-allow-origin': APP },
    body: '{"error":"temporarily_unavailable"}',
  })

for (const [nome, falha] of [
  ['metadados 500', comStatus(500)],
  ['metadados 503', comStatus(503)],
]) {
  test(`P-5: ${nome} → tela de erro, 1 tentativa; Tentar de novo falha de novo e depois entra`, async ({ page }) => {
    const metadados = contar(page, METADADOS)
    await page.route(METADADOS, falha)
    await page.goto('/hidrologia')
    await expect(page.getByRole('alert')).toHaveText(SEM_LOGIN)
    await page.waitForTimeout(2000)
    expect(metadados).toHaveLength(1)

    await page.getByRole('button', { name: 'Tentar de novo' }).click()
    await expect.poll(() => metadados.length).toBe(2)
    await expect(page.getByRole('alert')).toHaveText(SEM_LOGIN)

    await page.unroute(METADADOS)
    await page.getByRole('button', { name: 'Tentar de novo' }).click()
    await enviarSenha(page)
    await expect(page).toHaveURL('/hidrologia')
    await expect(abas(page)).toHaveCount(6)
  })
}

for (const [nome, falha] of [
  ['/token 500', comStatus(500)],
  ['/token 503', comStatus(503)],
  ['/token recusado', (rota) => rota.abort('connectionrefused')],
]) {
  test(`D27: ${nome} → tela de erro sem laço; Tentar de novo recuperado entra no app`, async ({ page }) => {
    const autorizacoes = contar(page, `${OIDC}/auth?`)
    const trocas = contar(page, `${OIDC}/token`)
    await page.route(`${OIDC}/token`, falha)
    await page.goto('/alertas')
    await enviarSenha(page)
    await expect(page.getByRole('alert')).toHaveText(SEM_LOGIN)
    await page.waitForTimeout(3000)
    expect([autorizacoes.length, trocas.length]).toEqual([1, 1])
    await expect(abas(page)).toHaveCount(0)

    await page.unroute(`${OIDC}/token`)
    await page.getByRole('button', { name: 'Tentar de novo' }).click()
    await expect(abas(page)).toHaveCount(6, { timeout: 5000 })
    await expect(campoDeSenha(page)).toHaveCount(0)
    console.log(`  pediu /alertas; depois do Tentar de novo está em ${new URL(page.url()).pathname}`)
  })
}

test('D27: /token mudo → espera visível e tela de erro em ~10 s', async ({ page }) => {
  await page.route(`${OIDC}/token`, penduar)
  await page.goto('/')
  await enviarSenha(page)
  await expect(page.getByRole('status')).toHaveText(ESPERA, { timeout: 2000 })
  const inicio = Date.now()
  await expect(page.getByRole('alert')).toHaveText(SEM_LOGIN, { timeout: 15000 })
  console.log(`  /token mudo: erro ${Date.now() - inicio} ms depois da espera aparecer`)
  expect(Date.now() - inicio).toBeGreaterThan(7000)
})

for (const caminho of ['/callback', '/callback?code=abc', '/callback?error=access_denied&state=xyz']) {
  test(`D27 adversarial: ${caminho} → um login novo só, sem app e sem laço`, async ({ page }) => {
    const autorizacoes = contar(page, `${OIDC}/auth?`)
    const eu = contar(page, `${process.env.VITE_API_URL}/api/me`)
    await page.goto(caminho)
    await expect(campoDeSenha(page)).toBeVisible()
    await page.waitForTimeout(2000)
    expect(autorizacoes).toHaveLength(1)
    expect(eu).toHaveLength(0)
  })
}

test('P-5: visual do app e contraste da tela de erro', async ({ page }) => {
  await page.route(`${KEYCLOAK}/**`, (rota) => rota.abort('connectionrefused'))
  await page.goto('/')
  await expect(page.locator('.flag-stripe')).toBeVisible()
  await expect(page.getByRole('banner')).toHaveText('PampaSentinel')
  const botao = page.getByRole('button', { name: 'Tentar de novo' })
  await expect(botao).toHaveCSS('background-color', 'rgb(0, 122, 46)')
  await exigirContraste(page, 'erro: título', page.getByRole('heading'))
  await exigirContraste(page, 'erro: botão', botao)
  await page.keyboard.press('Tab')
  await expect(botao).toBeFocused()
  expect(await botao.evaluate((b) => parseFloat(getComputedStyle(b).outlineWidth))).toBeGreaterThanOrEqual(2)
  await foto(page, 'p5-erro')
})

// ---------- P-9 ----------

test('P-9: Keycloak lento → esqueleto em menos de 2 s e, quando responde, formulário', async ({ page }) => {
  let soltar
  const solto = new Promise((ok) => (soltar = ok))
  await page.route(`${KEYCLOAK}/**`, async (rota) => {
    await solto
    await rota.continue()
  })
  const inicio = Date.now()
  await page.goto('/alertas')
  await expect(page.getByRole('status')).toHaveText(ESPERA, { timeout: 2000 })
  console.log(`  P-9: espera visível em ${Date.now() - inicio} ms`)
  expect(Date.now() - inicio).toBeLessThan(2000)
  await expect(page.locator('.flag-stripe')).toBeVisible()
  await expect(page.getByRole('banner')).toHaveText('PampaSentinel')
  await exigirContraste(page, 'espera: texto', page.getByRole('status'))
  await foto(page, 'p9-espera')
  await page.waitForTimeout(4000)
  await expect(page.getByRole('status')).toHaveText(ESPERA)
  await expect(page.getByRole('alert')).toHaveCount(0)
  soltar()
  await enviarSenha(page)
  await expect(page).toHaveURL('/alertas')
})

test('P-9: Keycloak mudo → espera até cair na tela da P-5 (~10 s)', async ({ page }) => {
  await page.route(`${KEYCLOAK}/**`, penduar)
  const inicio = Date.now()
  await page.goto('/alertas')
  await expect(page.getByRole('status')).toHaveText(ESPERA, { timeout: 2000 })
  await expect(page.getByRole('alert')).toHaveText(SEM_LOGIN, { timeout: 15000 })
  const total = Date.now() - inicio
  console.log(`  P-9: tela de erro em ${total} ms`)
  expect(total).toBeGreaterThan(9000)
  expect(total).toBeLessThan(13000)
  await expect(page.getByText(ESPERA)).toHaveCount(0)
})

// ---------- P-7 ----------

const voltar = (page) => page.getByRole('link', { name: 'Voltar ao PampaSentinel' })

async function seguirVolta(page) {
  expect(new URL(await voltar(page).getAttribute('href')).origin).toBe(APP)
  await exigirContraste(page, 'link de volta', voltar(page))
  await voltar(page).click()
}

test('P-7: tela "Você saiu" tem o link de volta, sem texto repetido', async ({ page }) => {
  await entrar(page)
  await page.goto(`${OIDC}/logout?client_id=pampasentinel-web`)
  await foto(page, 'p7-confirmar-saida')
  await page.locator('#kc-logout').click()
  await expect(voltar(page)).toBeVisible()
  await foto(page, 'p7-saiu')
  const texto = await page.locator('.pf-v5-c-login__main').innerText()
  console.log(`  tela de saída: ${texto.replace(/\s+/g, ' ')}`)
  const linhas = texto.split('\n').map((l) => l.trim()).filter(Boolean)
  expect(new Set(linhas).size).toBe(linhas.length)
  await seguirVolta(page)
  await expect(campoDeSenha(page)).toBeVisible()
})

test('P-7: tela de erro do Keycloak (redirect_uri inválido) tem o link de volta', async ({ page }) => {
  await page.goto(
    `${OIDC}/auth?client_id=pampasentinel-web&response_type=code&redirect_uri=http%3A%2F%2Fevil.example%2Fx`,
  )
  await expect(voltar(page)).toBeVisible()
  await foto(page, 'p7-erro-redirect')
  await seguirVolta(page)
  await expect(campoDeSenha(page)).toBeVisible()
})

test('P-7: formulário sem o cookie → mensagem cita o link, e o link volta ao app', async ({ page, context }) => {
  await page.goto('/')
  await expect(campoDeSenha(page)).toBeVisible()
  await context.clearCookies()
  await enviarSenha(page)
  await expect(voltar(page)).toBeVisible()
  await expect(page.locator('body')).toContainText('Clique em "Voltar ao PampaSentinel"')
  await foto(page, 'p7-sem-cookie')
  await seguirVolta(page)
  await expect(campoDeSenha(page)).toBeVisible()
})

test('P-7 (registro): /logout sem client_id', async ({ page }) => {
  await entrar(page)
  await page.goto(`${OIDC}/logout`)
  await page.locator('#kc-logout').click()
  await expect(page.locator('#kc-page-title')).toBeVisible()
  console.log(`  sem client_id: link de volta presente? ${(await voltar(page).count()) > 0}`)
})

// ---------- P-8 (uma única senha errada) ----------

test('P-8: usuário inexistente recebe o mesmo aviso de bloqueio', { tag: '@senha-errada' }, async ({ page }) => {
  const eu = contar(page, `${process.env.VITE_API_URL}/api/me`)
  await page.goto('/')
  await enviarSenha(page, 'qa.nao.existe', 'senha-errada-do-qa')
  const aviso = page.getByText(BLOQUEIO)
  await expect(aviso).toBeVisible()
  expect(new URL(page.url()).origin).toBe(KEYCLOAK)
  expect(eu).toHaveLength(0)
  await exigirContraste(page, 'aviso de bloqueio', aviso)
  await foto(page, 'p8-aviso')
})

// ---------- P-6 ----------

test('P-6: o mesmo favicon no app e no login', async ({ page, request }) => {
  const icone = async () =>
    request.get(await page.locator('link[rel~="icon"]').first().evaluate((l) => l.href))
  await page.route(`${KEYCLOAK}/**`, (rota) => rota.abort())
  await page.goto('/')
  const doApp = await icone()
  await page.unroute(`${KEYCLOAK}/**`)
  await page.goto('/')
  await expect(campoDeSenha(page)).toBeVisible()
  const doLogin = await icone()
  expect([doApp.status(), doLogin.status()]).toEqual([200, 200])
  expect(await doLogin.text()).toBe(await doApp.text())
  expect(await doApp.text()).toBe(readFileSync(join(__dirname, '..', 'frontend', 'public', 'favicon.svg'), 'utf8'))
})

// ---------- pointer: coarse ----------

async function medir(page, rotulo, alvo, { largura = false } = {}) {
  await expect(alvo).toBeVisible()
  const caixa = await alvo.boundingBox()
  console.log(`  alvo ${rotulo}: ${Math.round(caixa.width * 10) / 10} x ${Math.round(caixa.height * 10) / 10}`)
  expect.soft(caixa.height, `${rotulo}: altura`).toBeGreaterThanOrEqual(48)
  if (largura) expect.soft(caixa.width, `${rotulo}: largura`).toBeGreaterThanOrEqual(48)
}

async function semRolagemHorizontal(page, rotulo) {
  const sobra = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  console.log(`  rolagem horizontal ${rotulo}: ${sobra} px`)
  expect.soft(sobra, rotulo).toBeLessThanOrEqual(0)
}

for (const largura of [360, 1024]) {
  test.describe(`toque, ${largura} px`, () => {
    test.use({ isMobile: true, hasTouch: true, viewport: { width: largura, height: 800 } })

    test(`alvos ≥ 48 px no login, no app e na saída (${largura} px)`, async ({ page }) => {
      await page.goto('/')
      await expect(campoDeSenha(page)).toBeVisible()
      expect(await page.evaluate(() => matchMedia('(pointer: coarse)').matches)).toBe(true)
      await medir(page, 'login: usuário', page.locator('#username'))
      await medir(page, 'login: senha', campoDeSenha(page))
      await medir(page, 'login: olho da senha', page.locator('[data-password-toggle]'), { largura: true })
      await medir(page, 'login: Entrar', page.locator('#kc-login'))
      await semRolagemHorizontal(page, 'login')
      await foto(page, `toque-${largura}-login`)

      await enviarSenha(page)
      await expect(abas(page)).toHaveCount(6)
      for (let i = 0; i < 6; i++) await medir(page, `aba ${ROTAS[i]}`, abas(page).nth(i))
      await medir(page, 'Sair', botaoSair(page), { largura: true })
      await semRolagemHorizontal(page, 'app')
      await foto(page, `toque-${largura}-app`)
      await abas(page).nth(3).tap()
      await expect(page).toHaveURL('/hidrologia')

      await page.goto(`${OIDC}/logout?client_id=pampasentinel-web`)
      await medir(page, 'saída: confirmar', page.locator('#kc-logout'))
      if (await voltar(page).count()) await medir(page, 'saída: link (confirmação)', voltar(page))
      await page.locator('#kc-logout').tap()
      await medir(page, 'saída: link de volta', voltar(page))
      await semRolagemHorizontal(page, 'saída')
      await foto(page, `toque-${largura}-saiu`)
    })

    test(`alvos ≥ 48 px nas telas de erro (${largura} px)`, async ({ page }) => {
      await page.goto(`${OIDC}/auth?client_id=pampasentinel-web&response_type=code&redirect_uri=http%3A%2F%2Fevil.example%2Fx`)
      await medir(page, 'erro do Keycloak: link de volta', voltar(page))
      await page.route(`${KEYCLOAK}/**`, (rota) => rota.abort('connectionrefused'))
      await page.goto('/')
      await medir(page, 'erro do app: Tentar de novo', page.getByRole('button', { name: 'Tentar de novo' }))
      await semRolagemHorizontal(page, 'erro do app')
      await foto(page, `toque-${largura}-erro-app`)
    })
  })
}
