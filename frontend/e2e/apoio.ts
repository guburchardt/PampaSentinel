import { expect, type Page } from '@playwright/test'

declare const process: { env: Record<string, string | undefined> }

export const KEYCLOAK = 'http://localhost:8190'
export const OIDC = `${KEYCLOAK}/realms/pampasentinel/protocol/openid-connect`
export const SEM_LOGIN = 'Não foi possível conectar ao serviço de login.'
export const ABAS = [
  'Visão geral',
  'Alertas',
  'Meteorologia',
  'Hidrologia',
  'Ocorrências',
  'População e vulnerabilidade',
]

function exigir(nome: string): string {
  const valor = process.env[nome]
  if (!valor) throw new Error(`Defina ${nome} no .env da raiz`)
  return valor
}

export const abas = (page: Page) => page.getByRole('tab')
export const campoDeSenha = (page: Page) => page.locator('#kc-form-login #password')

/**
 * Envia o formulário do Keycloak sem a senha aparecer em relatório: o `fill` a repetiria no log de uma falha, e o
 * `error-context.md` copia o valor de todo campo visível. Por isso ela entra pelo DOM, num campo já escondido.
 */
export async function enviarSenha(page: Page, senha = exigir('KEYCLOAK_DEV_SENHA')) {
  await page.locator('#username').fill(exigir('KEYCLOAK_DEV_USUARIO'))
  await campoDeSenha(page).evaluate((campo: HTMLInputElement, valor) => {
    campo.type = 'hidden'
    campo.value = valor
  }, senha)
  await page.locator('#kc-login').click()
}

export async function entrar(page: Page, caminho = '/') {
  await page.goto(caminho)
  await enviarSenha(page)
  await expect(abas(page)).toHaveText(ABAS)
}

/** Lista, que vai crescendo, dos pedidos cujo caminho termina assim. */
export function pedidos(page: Page, fim: string): string[] {
  const lista: string[] = []
  page.on('request', (pedido) => {
    const { pathname } = new URL(pedido.url())
    if (pathname.endsWith(fim)) lista.push(pathname)
  })
  return lista
}
