import { expect, test } from '@playwright/test'

import { KEYCLOAK } from './apoio.ts'

// REV-R1-B-4: Keycloak que aceita a conexão e não responde. Até o tempo limite de 10 s (D27), o operador não pode
// ficar diante de uma página branca: precisa ver o app dizendo que está conectando ao serviço de login.
test('Keycloak lento ao abrir: a espera mostra o app, nunca página em branco', async ({ page, context }) => {
  await context.route(`${KEYCLOAK}/**`, () => new Promise(() => {}))

  await page.goto('/alertas')

  await expect(page.locator('body')).not.toHaveText(/^\s*$/, { timeout: 2000 })
  await expect(page.getByText('PampaSentinel')).toBeVisible({ timeout: 2000 })
})
