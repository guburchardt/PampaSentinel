import { OidcClient, User, UserManager } from 'oidc-client-ts'
import { afterEach, describe, expect, test, vi } from 'vitest'

import { configuracaoOidc } from './oidc'

afterEach(() => {
  localStorage.clear()
  sessionStorage.clear()
})

describe('configuração do OIDC (D21)', () => {
  test('o usuário e o token ficam só em memória', async () => {
    const gestor = new UserManager(configuracaoOidc())

    await gestor.storeUser(
      new User({
        access_token: 'eyJ.segredo',
        refresh_token: 'eyJ.renovacao',
        token_type: 'Bearer',
        profile: { sub: '1', iss: 'i', aud: 'a', exp: 0, iat: 0 },
      }),
    )

    expect((await gestor.getUser())?.access_token).toBe('eyJ.segredo')
    expect(localStorage).toHaveLength(0)
    expect(sessionStorage).toHaveLength(0)
  })

  test('pede code com PKCE S256 e guarda só o state no sessionStorage', async () => {
    const cliente = new OidcClient({
      ...configuracaoOidc(),
      metadata: { authorization_endpoint: 'http://keycloak.test/auth' },
    })

    const { url } = await cliente.createSigninRequest({ state: { voltarPara: '/alertas' } })

    const pedido = new URL(url).searchParams
    expect(pedido.get('response_type')).toBe('code')
    expect(pedido.get('code_challenge_method')).toBe('S256')
    expect(pedido.get('code_challenge')).toHaveLength(43)
    expect(pedido.get('scope')).toBe('openid profile')
    expect(pedido.get('redirect_uri')).toBe(`${window.location.origin}/callback`)
    expect(sessionStorage).toHaveLength(1)
    expect(JSON.stringify(sessionStorage)).toContain('voltarPara')
    expect(JSON.stringify(sessionStorage)).not.toContain('eyJ')
    expect(localStorage).toHaveLength(0)
  })

  test('desiste do Keycloak que não responde (D27)', () => {
    expect(configuracaoOidc().requestTimeoutInSeconds).toBe(10)
  })

  test('volta do logout para a raiz do app', () => {
    expect(configuracaoOidc().post_logout_redirect_uri).toBe(`${window.location.origin}/`)
  })

  test('variável de ambiente ausente é erro com o nome dela', () => {
    vi.stubEnv('VITE_OIDC_AUTHORITY', '')

    expect(() => configuracaoOidc()).toThrow('VITE_OIDC_AUTHORITY')
    vi.unstubAllEnvs()
  })
})
