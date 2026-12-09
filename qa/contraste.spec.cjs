const { randomBytes } = require('node:crypto')
const { mkdirSync, writeFileSync } = require('node:fs')
const { join } = require('node:path')
const { test, expect } = require('@playwright/test')

const KEYCLOAK = 'http://localhost:8190'
const REALM = `${KEYCLOAK}/realms/pampasentinel`
const OIDC = `${REALM}/protocol/openid-connect`
const ADMIN = `${KEYCLOAK}/admin/realms/pampasentinel`
const ROTAS = ['visao-geral', 'alertas', 'meteorologia', 'hidrologia', 'ocorrencias', 'populacao']
const TELAS = [
  { largura: 1440, altura: 900 },
  { largura: 360, altura: 740 },
]
const PASTA = join(__dirname, '..', '.maestri', 'capturas', 'R1-B-ROTEIRO')
mkdirSync(PASTA, { recursive: true })

// Usuária própria do QA: não mexe na contagem de senhas erradas do usuário de dev. Apagada no fim.
const QA = { username: 'qa.contraste', senha: `Qa-${randomBytes(18).toString('base64url')}` }
const medidas = []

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
const apagarQa = async () => {
  for (const { id } of await buscarQa()) await admin('DELETE', `/users/${id}`)
}

test.beforeAll(async () => {
  await apagarQa()
  await admin('POST', '/users', {
    username: QA.username,
    firstName: 'Maria',
    lastName: 'Contraste',
    email: 'qa.contraste@example.org',
    emailVerified: true,
    enabled: true,
    attributes: { organizacao_id: ['00000000-0000-4000-8000-000000000001'] },
    credentials: [{ type: 'password', value: QA.senha, temporary: false }],
  })
})
test.afterAll(async () => {
  await apagarQa()
  writeFileSync(join(PASTA, 'contraste.json'), JSON.stringify(medidas, null, 2))
})

const campoDeSenha = (page) => page.locator('#kc-form-login #password')

// A senha entra pelo DOM, num campo escondido, para não aparecer em relatório de falha.
async function enviarSenha(page, senha = QA.senha) {
  await page.locator('#username').fill(QA.username)
  await campoDeSenha(page).evaluate((campo, valor) => {
    campo.type = 'hidden'
    campo.value = valor
  }, senha)
  await page.locator('#kc-login').click()
}

/** Mede cada texto visível da página: cor composta sobre os fundos de todos os ancestrais. */
function medirPagina() {
  const analisar = (c) => {
    const m = c.match(/[\d.]+/g).map(Number)
    return { rgb: m.slice(0, 3), a: m.length > 3 ? m[3] : 1 }
  }
  const compor = (topo, base) => topo.rgb.map((v, i) => v * topo.a + base[i] * (1 - topo.a))
  const luz = (rgb) =>
    rgb
      .map((v) => v / 255)
      .map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
      .reduce((s, v, i) => s + v * [0.2126, 0.7152, 0.0722][i], 0)
  const hex = (rgb) => '#' + rgb.map((v) => Math.round(v).toString(16).padStart(2, '0')).join('').toUpperCase()
  const fundoDe = (el) => {
    const cadeia = []
    let comImagem = false
    for (let no = el; no; no = no.parentElement) {
      const e = getComputedStyle(no)
      if (e.backgroundImage !== 'none') comImagem = true
      cadeia.push(analisar(e.backgroundColor))
      if (analisar(e.backgroundColor).a === 1) break
    }
    let fundo = [255, 255, 255]
    for (const camada of cadeia.reverse()) fundo = compor(camada, fundo)
    return { fundo, comImagem }
  }
  const visivel = (el) => {
    const r = el.getBoundingClientRect()
    if (r.width === 0 || r.height === 0) return false
    for (let no = el; no; no = no.parentElement) {
      const e = getComputedStyle(no)
      if (e.display === 'none' || e.visibility === 'hidden' || Number(e.opacity) === 0) return false
    }
    return true
  }
  const saida = []
  const registrar = (el, textoVisto, cor, tamanho, peso, rotuloExtra) => {
    const { fundo, comImagem } = fundoDe(el)
    const texto = compor(cor, fundo)
    const [a, b] = [luz(texto), luz(fundo)].sort((x, y) => y - x)
    const grande = tamanho >= 24 || (tamanho >= 18.66 && peso >= 700)
    saida.push({
      texto: textoVisto.replace(/\s+/g, ' ').trim().slice(0, 50),
      elemento: `${el.tagName.toLowerCase()}${el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : ''}${rotuloExtra}`,
      cor: hex(texto),
      fundo: hex(fundo),
      razao: Math.round(((a + 0.05) / (b + 0.05)) * 100) / 100,
      tamanho: Math.round(tamanho * 10) / 10,
      peso,
      grande,
      fundoComImagem: comImagem,
    })
  }
  for (const el of document.body.querySelectorAll('*')) {
    if (!visivel(el)) continue
    const e = getComputedStyle(el)
    for (const no of el.childNodes) {
      if (no.nodeType === 3 && no.textContent.trim()) {
        registrar(el, no.textContent, analisar(e.color), parseFloat(e.fontSize), Number(e.fontWeight), '')
      }
    }
    if (el.matches('input, textarea')) {
      if (el.value && el.type !== 'hidden' && el.type !== 'checkbox') {
        registrar(el, '(valor digitado)', analisar(e.color), parseFloat(e.fontSize), Number(e.fontWeight), '[valor]')
      }
      const p = el.getAttribute('placeholder')
      if (p) {
        const ph = getComputedStyle(el, '::placeholder')
        registrar(el, p, analisar(ph.color), parseFloat(e.fontSize), Number(e.fontWeight), '[placeholder]')
      }
    }
  }
  return saida
}

async function medir(page, tela, largura, alvo = 4.5) {
  await page.waitForTimeout(300)
  const itens = await page.evaluate(medirPagina)
  await page.screenshot({ path: join(PASTA, `${tela}-${largura}.png`) })
  const pares = new Map()
  for (const i of itens) {
    const chave = `${i.cor}|${i.fundo}|${i.grande}`
    const atual = pares.get(chave)
    if (atual) atual.usos += 1
    else pares.set(chave, { ...i, usos: 1 })
  }
  for (const par of pares.values()) {
    const minimo = par.grande ? 3 : alvo
    medidas.push({ tela, largura, ...par, minimo, passa: par.razao >= minimo })
    console.log(
      `  ${par.razao >= minimo ? 'ok ' : 'XX '} ${tela} ${largura}px  ${par.cor} sobre ${par.fundo}  ${par.razao}:1 (mín. ${minimo})  ${par.tamanho}px/${par.peso}  "${par.texto}"  ×${par.usos}${par.fundoComImagem ? '  [fundo com imagem: conferir à vista]' : ''}`,
    )
  }
  return [...pares.values()].filter((p) => p.razao < (p.grande ? 3 : alvo))
}

for (const { largura, altura } of TELAS) {
  test.describe(`${largura} px`, () => {
    test.use({ viewport: { width: largura, height: altura } })

    test('login do Keycloak (formulário)', async ({ page }) => {
      await page.goto('/')
      await expect(campoDeSenha(page)).toBeVisible()
      expect(await medir(page, 'keycloak-login', largura)).toEqual([])
      await page.locator('#username').focus()
      await page.screenshot({ path: join(PASTA, `keycloak-login-foco-${largura}.png`) })
    })

    test('app: as 6 abas, uma por uma', async ({ page }) => {
      await page.goto('/')
      await enviarSenha(page)
      await expect(page.getByRole('tab')).toHaveCount(6)
      const reprovados = []
      for (const rota of ROTAS) {
        await page.goto(`/${rota}`)
        await expect(page.getByRole('tab', { selected: true })).toBeVisible()
        reprovados.push(...(await medir(page, `app-${rota}`, largura)))
      }
      expect(reprovados).toEqual([])
    })

    test('app: tela de erro e tela de espera', async ({ page }) => {
      await page.route(`${KEYCLOAK}/**`, (rota) => rota.abort('connectionrefused'))
      await page.goto('/')
      await expect(page.getByRole('button', { name: 'Tentar de novo' })).toBeVisible()
      expect(await medir(page, 'app-erro', largura)).toEqual([])
    })

    test('app: espera enquanto o Keycloak responde', async ({ page }) => {
      let soltar
      const solto = new Promise((ok) => (soltar = ok))
      await page.route(`${KEYCLOAK}/**`, async (rota) => {
        await solto
        await rota.continue()
      })
      await page.goto('/alertas')
      await expect(page.getByRole('status')).toBeVisible()
      const reprovados = await medir(page, 'app-espera', largura)
      soltar()
      expect(reprovados).toEqual([])
    })

    test('Keycloak: confirmar saída, saiu e erro de redirect', async ({ page }) => {
      await page.goto('/')
      await enviarSenha(page)
      await expect(page.getByRole('tab')).toHaveCount(6)
      await page.goto(`${OIDC}/logout?client_id=pampasentinel-web`)
      await expect(page.locator('#kc-logout')).toBeVisible()
      const r1 = await medir(page, 'keycloak-confirmar-saida', largura)
      await page.locator('#kc-logout').click()
      await expect(page.getByRole('link', { name: 'Voltar ao PampaSentinel' })).toBeVisible()
      const r2 = await medir(page, 'keycloak-saiu', largura)
      await page.goto(
        `${OIDC}/auth?client_id=pampasentinel-web&response_type=code&redirect_uri=http%3A%2F%2Fevil.example%2Fx`,
      )
      await expect(page.getByRole('link', { name: 'Voltar ao PampaSentinel' })).toBeVisible()
      const r3 = await medir(page, 'keycloak-erro-redirect', largura)
      expect([...r1, ...r2, ...r3]).toEqual([])
    })
  })
}

// Uma senha errada só (a usuária é do QA): mede a mensagem de bloqueio em 1440 e, na mesma página, em 360.
test('Keycloak: aviso de senha errada (1440 e 360 na mesma página)', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto('/')
  await enviarSenha(page, 'senha-errada-do-qa')
  await expect(page.getByText('Depois de 5 tentativas erradas')).toBeVisible()
  const r1 = await medir(page, 'keycloak-senha-errada', 1440)
  await page.setViewportSize({ width: 360, height: 740 })
  const r2 = await medir(page, 'keycloak-senha-errada', 360)
  expect([...r1, ...r2]).toEqual([])
})
