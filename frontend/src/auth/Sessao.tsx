import type { User, UserManager } from 'oidc-client-ts'
import { useEffect, useEffectEvent, useState, type ReactNode } from 'react'
import { AuthProvider, useAuth } from 'react-oidc-context'
import { matchPath, useLocation, useNavigate } from 'react-router'

import { buscarNome } from '../api/cliente'
import { ABAS } from '../components/abas'
import { CAMINHO_CALLBACK } from './oidc'
import { ErroDeLogin, EsperaDoLogin } from './TelaDeLogin'

/**
 * Mensagem do oidc-client-ts 3.5.0 para um state que este navegador não guardou (readSigninResponseState).
 * A biblioteca não dá um tipo próprio; o teste com ela de verdade quebra se o texto mudar.
 */
const STATE_DESCONHECIDO = 'No matching state found in storage'

type Conta = { nome: string; sair: () => void }
type Filhos = (conta: Conta) => ReactNode

/** Aba pedida antes do login. Só rota conhecida: o valor volta de fora da memória do app. */
function destino(estado: unknown): string {
  const pedido = (estado as { voltarPara?: unknown } | undefined)?.voltarPara
  const aba = ABAS.find(({ rota }) => typeof pedido === 'string' && matchPath(rota, pedido))
  return (aba ?? ABAS[0]).rota
}

/** Nome pelo GET /api/me. Se a API falhar, o app fica sem nome: novo login viraria laço. */
function useNome(token: string | undefined): string {
  const [nome, setNome] = useState('')

  useEffect(() => {
    if (!token) return undefined
    const cancelamento = new AbortController()
    buscarNome(token, cancelamento.signal).then(setNome, (erro: unknown) => {
      if (!cancelamento.signal.aborted) console.error('Nome do usuário indisponível:', erro)
    })
    return () => {
      cancelamento.abort()
    }
  }, [token])

  return nome
}

function Guarda({ children }: { children: Filhos }) {
  const auth = useAuth()
  const { isLoading, isAuthenticated, activeNavigator, error } = auth
  const { pathname } = useLocation()
  const nome = useNome(isAuthenticated ? auth.user?.access_token : undefined)

  // activeNavigator: durante o Sair o usuário já saiu da memória e não se entra de novo.
  const semSessao = !isLoading && !isAuthenticated && !activeNavigator
  // Só state desconhecido começa um login novo. Rede, tempo limite ou erro do Keycloak mostram a tela:
  // tentar sozinho de novo viraria laço (D27). Callback sem state nem chega a ser processado.
  const stateVelho = error?.source === 'signinCallback' && error.message === STATE_DESCONHECIDO
  const falhou = error !== undefined && !stateVelho
  const deveEntrar = semSessao && !falhou

  const entrar = useEffectEvent(() => void auth.signinRedirect({ state: { voltarPara: pathname } }))

  useEffect(() => {
    if (deveEntrar) entrar()
  }, [deveEntrar])

  if (semSessao && falhou) return <ErroDeLogin />
  // Sem sessão e sem erro é espera (carregando, indo ao Keycloak ou saindo).
  // A biblioteca marca o login antes do onSigninCallback: montar o app ainda no /callback faria
  // a rota curinga redirecionar por cima da aba pedida.
  if (!isAuthenticated || matchPath(CAMINHO_CALLBACK, pathname)) return <EsperaDoLogin />
  return children({ nome, sair: () => void auth.signoutRedirect() })
}

/** Só mostra o app com sessão; sem ela, leva ao login do Keycloak. */
export function Sessao({ gestor, children }: { gestor: UserManager; children: Filhos }) {
  const navegar = useNavigate()

  return (
    <AuthProvider
      userManager={gestor}
      onSigninCallback={(usuario: User | undefined) =>
        navegar(destino(usuario?.state), { replace: true })
      }
    >
      <Guarda>{children}</Guarda>
    </AuthProvider>
  )
}
