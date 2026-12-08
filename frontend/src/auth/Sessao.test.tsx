import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { OidcClient, User, UserManager } from 'oidc-client-ts'
import { StrictMode } from 'react'
import { MemoryRouter, useLocation } from 'react-router'
import { afterEach, describe, expect, test, vi } from 'vitest'

import { App } from '../App'
import { configuracaoOidc } from './oidc'
import { Sessao } from './Sessao'

const usuario = () =>
  new User({
    access_token: 'token-de-acesso',
    token_type: 'Bearer',
    expires_at: Math.floor(Date.now() / 1000) + 300,
    profile: { sub: '1', iss: 'i', aud: 'a', exp: 0, iat: 0 },
  })

/** O redirecionamento real só resolve se a página voltar do cache do navegador. */
const semFim = () => new Promise<never>(() => undefined)

/** Aceita o pedido e só termina quando quem pediu desiste. */
const semResposta: typeof fetch = (_, opcoes) =>
  new Promise((_ok, falhar) => {
    opcoes?.signal?.addEventListener('abort', () => {
      falhar(new DOMException('abortado', 'AbortError'))
    })
  })

type Falha = { token?: typeof fetch; resposta?: string }

function gestorFalso() {
  const gestor = new UserManager({ ...configuracaoOidc(), automaticSilentRenew: false })
  const entrar = vi.spyOn(gestor, 'signinRedirect').mockImplementation(semFim)
  return { gestor, entrar }
}

const apiResponde = (status: number, corpo: unknown) => {
  const busca = vi.fn<typeof fetch>(() => Promise.resolve(Response.json(corpo, { status })))
  vi.stubGlobal('fetch', busca)
  return busca
}

function Rota() {
  return <output data-testid="rota">{useLocation().pathname}</output>
}

function abrir(gestor: UserManager, caminho = '/alertas') {
  render(
    <StrictMode>
      <MemoryRouter initialEntries={[caminho]}>
        <Sessao gestor={gestor}>
          {({ nome, sair }) => (
            <>
              <p data-testid="nome">{nome}</p>
              <button type="button" onClick={sair}>
                Sair
              </button>
            </>
          )}
        </Sessao>
        <Rota />
      </MemoryRouter>
    </StrictMode>,
  )
}

const assentar = () => act(() => new Promise((ok) => setTimeout(ok, 20)))
const nome = () => screen.queryByTestId('nome')?.textContent
const telaDeErro = () => screen.queryByRole('alert')?.textContent
const MENSAGEM = 'Não foi possível conectar ao serviço de login.'
// Pelo texto: o <output> da rota, neste arquivo, também tem o papel status.
const espera = () => screen.queryByText('Conectando ao serviço de login…')?.getAttribute('role')

afterEach(() => {
  window.history.replaceState(null, '', '/')
  sessionStorage.clear()
})

describe('sem sessão', () => {
  test('vai ao login levando a aba pedida e não mostra o app', async () => {
    const { gestor, entrar } = gestorFalso()
    const busca = apiResponde(200, {})

    abrir(gestor, '/hidrologia')
    await assentar()

    expect(entrar).toHaveBeenCalledExactlyOnceWith({ state: { voltarPara: '/hidrologia' } })
    expect(nome()).toBeUndefined()
    expect(busca).not.toHaveBeenCalled()
  })

  test('login que falha ao redirecionar não vira laço', async () => {
    const { gestor, entrar } = gestorFalso()
    entrar.mockRejectedValue(new Error('Keycloak fora do ar'))

    abrir(gestor)
    await assentar()

    expect(entrar).toHaveBeenCalledOnce()
    expect(nome()).toBeUndefined()
  })

  /** Biblioteca real, rede recusada: é o que o navegador vê com o Keycloak parado. */
  test.each(['/alertas', '/callback?code=abc&state=xyz'])(
    'Keycloak fora ao abrir %s mostra o erro, sem laço',
    async (caminho) => {
      window.history.replaceState(null, '', caminho)
      const rede = vi.fn<typeof fetch>(() => Promise.reject(new TypeError('Failed to fetch')))
      vi.stubGlobal('fetch', rede)

      abrir(new UserManager(configuracaoOidc()), window.location.pathname)
      await assentar()
      const tentativas = rede.mock.calls.length
      await assentar()

      expect(telaDeErro()).toBe(MENSAGEM)
      expect(nome()).toBeUndefined()
      expect(tentativas).toBeGreaterThan(0)
      expect(rede.mock.calls).toHaveLength(tentativas)
    },
  )

  test('Tentar de novo recarrega a página', async () => {
    const { gestor, entrar } = gestorFalso()
    entrar.mockRejectedValue(new Error('Keycloak fora do ar'))
    const recarregar = vi.spyOn(window.history, 'go').mockImplementation(() => undefined)
    abrir(gestor)
    await assentar()

    fireEvent.click(screen.getByRole('button', { name: 'Tentar de novo' }))

    expect(recarregar).toHaveBeenCalledExactlyOnceWith(0)
    recarregar.mockRestore()
  })

  test('Keycloak que aceita a conexão e não responde mostra o erro no tempo limite', async () => {
    const rede = vi.fn(semResposta)
    vi.stubGlobal('fetch', rede)

    abrir(new UserManager({ ...configuracaoOidc(), requestTimeoutInSeconds: 0.01 }))

    await waitFor(() => {
      expect(telaDeErro()).toBe(MENSAGEM)
    })
    expect(espera()).toBeUndefined()
    await assentar()
    expect(rede).toHaveBeenCalledOnce()
  })

  test('indo ao login não pisca a tela de erro', async () => {
    const { gestor } = gestorFalso()

    abrir(gestor)
    await assentar()

    expect(telaDeErro()).toBeUndefined()
    expect(espera()).toBe('status')
    expect(screen.getByText('PampaSentinel')).toBeDefined()
  })

  test('enquanto lê a sessão mostra a espera, não página em branco', () => {
    const { gestor, entrar } = gestorFalso()
    vi.spyOn(gestor, 'getUser').mockImplementation(semFim)

    abrir(gestor)

    expect(espera()).toBe('status')
    expect(entrar).not.toHaveBeenCalled()
  })

  test('Keycloak que demora a responder mostra a espera, não o erro', async () => {
    vi.stubGlobal('fetch', vi.fn(semResposta))

    abrir(new UserManager(configuracaoOidc()))
    await assentar()

    expect(espera()).toBe('status')
    expect(telaDeErro()).toBeUndefined()
  })
})

describe('com sessão', () => {
  test('mostra o app com o nome que a API devolve', async () => {
    const { gestor, entrar } = gestorFalso()
    await gestor.storeUser(usuario())
    const busca = apiResponde(200, { nome: 'Maria Souza', usuario: 'maria.souza' })

    abrir(gestor)

    await waitFor(() => {
      expect(nome()).toBe('Maria Souza')
    })
    expect(espera()).toBeUndefined()
    const [url, opcoes] = busca.mock.lastCall ?? []
    expect(url).toBe('http://api.test/api/me')
    expect(opcoes?.headers).toStrictEqual({ Authorization: 'Bearer token-de-acesso' })
    expect(entrar).not.toHaveBeenCalled()
  })

  test.each([401, 500])('API com %i deixa o app sem nome, sem novo login', async (status) => {
    const { gestor, entrar } = gestorFalso()
    await gestor.storeUser(usuario())
    const aviso = vi.spyOn(console, 'error').mockImplementation(() => undefined)
    apiResponde(status, { codigo: 'x' })

    abrir(gestor)
    await assentar()

    expect(nome()).toBe('')
    expect(entrar).not.toHaveBeenCalled()
    expect(aviso).toHaveBeenCalled()
    expect(aviso.mock.calls.flat().map(String).join(' ')).not.toContain('token-de-acesso')
  })

  test('Sair encerra a sessão no Keycloak e não entra de novo no meio do caminho', async () => {
    const { gestor, entrar } = gestorFalso()
    await gestor.storeUser(usuario())
    apiResponde(200, { nome: 'Maria Souza' })
    const sair = vi.spyOn(gestor, 'signoutRedirect').mockImplementation(async () => {
      await gestor.removeUser()
      await semFim()
    })
    abrir(gestor)
    await assentar()

    fireEvent.click(screen.getByRole('button', { name: 'Sair' }))
    await assentar()

    expect(sair).toHaveBeenCalledOnce()
    expect(nome()).toBeUndefined()
    expect(espera()).toBe('status')
    expect(entrar).not.toHaveBeenCalled()
  })

  test('renovação silenciosa que falha mantém o app aberto, sem tela de erro', async () => {
    const { gestor, entrar } = gestorFalso()
    await gestor.storeUser(usuario())
    apiResponde(200, { nome: 'Maria Souza' })
    abrir(gestor)
    await assentar()

    await act(() => gestor.events._raiseSilentRenewError(new Error('Keycloak fora do ar')))
    await assentar()

    expect(nome()).toBe('Maria Souza')
    expect(telaDeErro()).toBeUndefined()
    expect(entrar).not.toHaveBeenCalled()
  })

  test('logout que falha não entra de novo sozinho', async () => {
    const { gestor, entrar } = gestorFalso()
    await gestor.storeUser(usuario())
    apiResponde(200, { nome: 'Maria Souza' })
    vi.spyOn(gestor, 'signoutRedirect').mockImplementation(async () => {
      await gestor.removeUser()
      throw new Error('Keycloak fora do ar')
    })
    abrir(gestor)
    await assentar()

    fireEvent.click(screen.getByRole('button', { name: 'Sair' }))
    await assentar()

    expect(entrar).not.toHaveBeenCalled()
    expect(telaDeErro()).toBe(MENSAGEM)
  })
})

describe('callback', () => {
  const noCallback = () => {
    window.history.replaceState(null, '', '/callback?code=abc&state=xyz')
  }

  test('state que o app não gerou não cria sessão e começa um login novo', async () => {
    noCallback()
    const { gestor, entrar } = gestorFalso()
    const busca = apiResponde(200, {})

    abrir(gestor, '/callback')
    await assentar()

    expect(entrar).toHaveBeenCalledOnce()
    expect(nome()).toBeUndefined()
    expect(busca).not.toHaveBeenCalled()
    expect(telaDeErro()).toBeUndefined()
  })

  /** Fluxo real da biblioteca: só a rede é falsa. Ela avisa o login antes do onSigninCallback. */
  async function voltarDoKeycloak(estado: unknown, falha: Falha = {}) {
    const config = {
      ...configuracaoOidc(),
      automaticSilentRenew: false,
      requestTimeoutInSeconds: 0.01,
      metadata: {
        issuer: 'http://keycloak.test/realms/teste',
        authorization_endpoint: 'http://keycloak.test/auth',
        token_endpoint: 'http://keycloak.test/token',
      },
    }
    const pedido = await new OidcClient(config).createSigninRequest({
      state: estado,
      request_type: 'si:r',
    })
    const parte = (valor: object) => btoa(JSON.stringify(valor)).replaceAll('=', '')
    const idToken = `${parte({ alg: 'RS256' })}.${parte({ sub: '1' })}.assinatura`
    const rede = vi.fn<typeof fetch>((url, opcoes) => {
      if (!(url as string).endsWith('/token')) {
        return Promise.resolve(Response.json({ nome: 'Maria Souza' }))
      }
      const corpo = { access_token: 'a', token_type: 'Bearer', expires_in: 300, id_token: idToken }
      return falha.token?.(url, opcoes) ?? Promise.resolve(Response.json(corpo))
    })
    vi.stubGlobal('fetch', rede)
    const resposta = falha.resposta ?? 'code=abc'
    window.history.replaceState(null, '', `/callback?${resposta}&state=${pedido.state.id}`)
    return Object.assign(new UserManager(config), { rede })
  }

  test.each<[string, Falha]>([
    ['rede no /token', { token: () => Promise.reject(new TypeError('Failed to fetch')) }],
    ['503 no /token', { token: () => Promise.resolve(new Response('', { status: 503 })) }],
    [
      'recusa do /token',
      { token: () => Promise.resolve(Response.json({ error: 'invalid_grant' }, { status: 400 })) },
    ],
    ['/token sem resposta', { token: semResposta }],
    ['erro devolvido pelo Keycloak', { resposta: 'error=temporarily_unavailable' }],
  ])('%s mostra a tela de erro, sem novo login', async (_, falha) => {
    const gestor = await voltarDoKeycloak({ voltarPara: '/alertas' }, falha)
    const entrar = vi.spyOn(gestor, 'signinRedirect').mockImplementation(semFim)

    abrir(gestor, '/callback')

    await waitFor(() => {
      expect(telaDeErro()).toBe(MENSAGEM)
    })
    await assentar()
    expect(entrar).not.toHaveBeenCalled()
    expect(nome()).toBeUndefined()
    expect(gestor.rede.mock.calls.length).toBeLessThanOrEqual(1)
  })

  test('callback sem state começa um login novo, uma vez', async () => {
    window.history.replaceState(null, '', '/callback?code=abc')
    const { gestor, entrar } = gestorFalso()

    abrir(gestor, '/callback')
    await assentar()

    expect(entrar).toHaveBeenCalledOnce()
    expect(telaDeErro()).toBeUndefined()
  })

  test.each([
    [{ voltarPara: '/meteorologia' }, '/meteorologia'],
    [{ voltarPara: '/populacao' }, '/populacao'],
    [{ voltarPara: '//outro.site' }, '/visao-geral'],
    [{ voltarPara: '/callback' }, '/visao-geral'],
    [{ voltarPara: 7 }, '/visao-geral'],
    [undefined, '/visao-geral'],
  ])('volta de %j para %s', async (estado, destino) => {
    const gestor = await voltarDoKeycloak(estado)

    render(
      <StrictMode>
        <MemoryRouter initialEntries={['/callback']}>
          <Sessao gestor={gestor}>
            {({ nome, sair }) => <App nomeUsuario={nome} onSair={sair} />}
          </Sessao>
          <Rota />
        </MemoryRouter>
      </StrictMode>,
    )

    await waitFor(() => {
      expect(screen.getByRole('banner').textContent).toContain('Maria Souza')
    })
    await assentar()
    expect(screen.getByTestId('rota').textContent).toBe(destino)
  })
})
