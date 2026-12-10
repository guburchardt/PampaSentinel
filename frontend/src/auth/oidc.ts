import { InMemoryWebStorage, WebStorageStateStore, type UserManagerSettings } from 'oidc-client-ts'

import { exigirEnv } from '../env'

export const CAMINHO_CALLBACK = '/callback'

/** Code + PKCE S256 (padrão da biblioteca) e token só em memória (D21). */
export function configuracaoOidc(): UserManagerSettings {
  return {
    authority: exigirEnv('VITE_OIDC_AUTHORITY'),
    client_id: exigirEnv('VITE_OIDC_CLIENT_ID'),
    redirect_uri: `${window.location.origin}${CAMINHO_CALLBACK}`,
    post_logout_redirect_uri: `${window.location.origin}/`,
    response_type: 'code',
    scope: 'openid profile',
    // Vale para os metadados e o /token: Keycloak que não responde vira a tela de erro (D27).
    requestTimeoutInSeconds: 10,
    // O padrão guardaria o token no sessionStorage.
    userStore: new WebStorageStateStore({ store: new InMemoryWebStorage() }),
    // Só o state e o verificador do PKCE, durante o redirecionamento. O padrão é o localStorage.
    stateStore: new WebStorageStateStore({ store: window.sessionStorage }),
  }
}
