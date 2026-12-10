// CA-6 / Q-CA6-1: conta cujo token não traz `name` mostra o nome de usuário (preferred_username) no cabeçalho do app.
// Segue UMA conta do começo ao fim: o Keycloak (representação da conta e claims do access token), a resposta de
// GET /api/me e o texto do cabeçalho, com uma captura da mesma conta.
// Só em Keycloak de TESTE: o perfil de usuário do Keycloak exige nome e sobrenome no login, então o teste relaxa essa
// exigência no realm e a restaura no fim (e apaga a conta).
const { randomBytes } = require('node:crypto')
const { mkdirSync, writeFileSync } = require('node:fs')
const { tmpdir } = require('node:os')
const { join } = require('node:path')
const { test, expect } = require('@playwright/test')

const KEYCLOAK = 'http://localhost:8190'
const ADMIN = `${KEYCLOAK}/admin/realms/pampasentinel`
const API_PADRAO = 'http://localhost:8040' // o que o front chama (VITE_API_URL)
const API_TESTE = `http://localhost:${process.env.QA_API_PORT ?? '8140'}` // a API de teste que valida o JWKS do Keycloak de teste
const CAPTURAS = process.env.QA_CAPTURAS ?? join(tmpdir(), 'qa-ca6-nome-vazio')
mkdirSync(CAPTURAS, { recursive: true })

const QA = { username: 'qa.sem.nome', senha: `Qa-${randomBytes(18).toString('base64url')}`, id: '' }
let perfilOriginal = null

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

const buscarQa = () => admin('GET', `/users?exact=true&username=${QA.username}`).then((r) => r.json())

async function apagarQa() {
  for (const { id } of await buscarQa()) await admin('DELETE', `/users/${id}`)
}

test.beforeAll(async () => {
  await apagarQa()
  perfilOriginal = await admin('GET', '/users/profile').then((r) => r.json())
  const relaxado = structuredClone(perfilOriginal)
  for (const atributo of relaxado.attributes) {
    if (atributo.name === 'firstName' || atributo.name === 'lastName') delete atributo.required
  }
  await admin('PUT', '/users/profile', relaxado)
  await admin('POST', '/users', {
    username: QA.username,
    email: 'qa.sem.nome@example.org',
    emailVerified: true,
    enabled: true,
    attributes: { organizacao_id: ['00000000-0000-4000-8000-000000000001'] },
    credentials: [{ type: 'password', value: QA.senha, temporary: false }],
  })
  QA.id = (await buscarQa())[0].id
})

test.afterAll(async () => {
  await apagarQa()
  if (perfilOriginal) await admin('PUT', '/users/profile', perfilOriginal)
})

test('Q-CA6-1: conta sem `name` — Keycloak, /api/me e cabeçalho mostram o nome de usuário', async ({ page }) => {
  const evidencia = {}

  // 1. Keycloak: a representação da conta não tem nome nem sobrenome.
  const conta = (await buscarQa())[0]
  evidencia.keycloak_conta = {
    username: conta.username,
    firstName: conta.firstName ?? null,
    lastName: conta.lastName ?? null,
  }
  expect(conta.firstName ?? '').toBe('')
  expect(conta.lastName ?? '').toBe('')

  // O front chama a API de VITE_API_URL (8040, a do Gustavo); aqui a chamada vai para a API de teste, que valida o JWKS
  // do Keycloak de teste. Os cabeçalhos seguem como o app os enviou.
  let claims = null
  await page.route(`${API_PADRAO}/api/me`, async (rota) => {
    const bearer = rota.request().headers().authorization ?? ''
    const [, carga] = bearer.replace('Bearer ', '').split('.')
    claims = JSON.parse(Buffer.from(carga, 'base64url').toString())
    await rota.continue({ url: `${API_TESTE}/api/me` })
  })
  const respostaMe = page.waitForResponse((r) => r.url().endsWith('/api/me') && r.request().method() === 'GET')

  // 2. Navegador: login da mesma conta pelo Keycloak.
  await page.goto('/')
  await page.locator('#username').fill(QA.username)
  await page.locator('#kc-form-login #password').evaluate((campo, valor) => {
    campo.type = 'hidden'
    campo.value = valor
  }, QA.senha)
  await page.locator('#kc-login').click()
  await expect(page.getByRole('tab')).toHaveCount(6)

  // 3. Claims do access token que o app enviou: sem `name` útil, com preferred_username.
  expect(claims).not.toBeNull()
  evidencia.token_claims = {
    name: claims.name ?? null,
    tem_claim_name: 'name' in claims,
    preferred_username: claims.preferred_username,
    given_name: claims.given_name ?? null,
    family_name: claims.family_name ?? null,
  }
  expect(typeof claims.name === 'string' ? claims.name.trim() : '').toBe('')
  expect(claims.preferred_username).toBe(QA.username)

  // 4. Resposta de GET /api/me: nome = preferred_username.
  const me = await (await respostaMe).json()
  evidencia.api_me = { status: 200, usuario: me.usuario, nome: me.nome }
  expect(me.usuario).toBe(QA.username)
  expect(me.nome).toBe(QA.username)

  // 5. Cabeçalho do app: o texto exibido é o nome de usuário.
  const cabecalho = page.locator('.top-bar-usuario')
  await expect(cabecalho).toHaveText(QA.username)
  evidencia.cabecalho = { texto: await cabecalho.innerText() }
  await page.screenshot({ path: join(CAPTURAS, 'ca6-conta-sem-nome-cabecalho.png') })

  writeFileSync(join(CAPTURAS, 'ca6-conta-sem-nome.json'), JSON.stringify(evidencia, null, 2))
  console.log(JSON.stringify(evidencia))
})
