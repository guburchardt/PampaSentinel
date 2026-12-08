import { expect, test } from '@playwright/test'

import { abas, campoDeSenha, enviarSenha, KEYCLOAK, OIDC, pedidos, SEM_LOGIN } from './apoio.ts'

/** Tempo para um laço de redirecionamento aparecer na contagem. */
const JANELA_DO_LACO = 2000

// O Keycloak do compose fica no ar: a falha é simulada na rota do navegador.
test('Keycloak fora ao abrir: tela de erro, uma tentativa e Tentar de novo (P-5)', async ({
  page,
  context,
}) => {
  const aoKeycloak: string[] = []
  page.on('request', (pedido) => {
    if (pedido.url().startsWith(KEYCLOAK)) aoKeycloak.push(new URL(pedido.url()).pathname)
  })
  await context.route(`${KEYCLOAK}/**`, (rota) => rota.abort('connectionrefused'))

  await page.goto('/')

  await expect(page.getByRole('alert')).toHaveText(SEM_LOGIN)
  await page.waitForTimeout(JANELA_DO_LACO)
  expect(aoKeycloak).toHaveLength(1)

  await context.unroute(`${KEYCLOAK}/**`)
  await page.getByRole('button', { name: 'Tentar de novo' }).click()
  await expect(campoDeSenha(page)).toBeVisible()
})

test('só o /token falhando: tela de erro, sem laço de login (D27)', async ({ page, context }) => {
  const autorizacoes = pedidos(page, '/openid-connect/auth')
  const trocas = pedidos(page, '/openid-connect/token')
  await context.route(`${OIDC}/token`, (rota) => rota.abort('connectionrefused'))
  await page.goto('/')

  await enviarSenha(page)

  await expect(page.getByRole('alert')).toHaveText(SEM_LOGIN)
  await page.waitForTimeout(JANELA_DO_LACO)
  expect(autorizacoes).toHaveLength(1)
  expect(trocas).toHaveLength(1)
  await expect(abas(page)).toHaveCount(0)
})
