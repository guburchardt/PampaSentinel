import type { ReactNode } from 'react'

import '../components/shell.css'
import './telaDeLogin.css'

/** Faixa e cabeçalho do app, sem a navegação: o que se vê enquanto não há sessão. */
function Esqueleto({ children }: { children: ReactNode }) {
  return (
    <div className="app-shell">
      <div className="flag-stripe" aria-hidden="true" />
      <header className="top-bar">
        <span className="top-bar-sistema">PampaSentinel</span>
      </header>
      <main className="tela-login">{children}</main>
    </div>
  )
}

/** O serviço de login ainda não respondeu (P-9): nunca página em branco. */
export function EsperaDoLogin() {
  return (
    <Esqueleto>
      <p role="status">Conectando ao serviço de login…</p>
    </Esqueleto>
  )
}

/** O serviço de login não respondeu (P-5). Recarregar a página repete o fluxo do começo. */
export function ErroDeLogin() {
  return (
    <Esqueleto>
      <div role="alert">
        <h1>Não foi possível conectar ao serviço de login.</h1>
      </div>
      <button
        type="button"
        className="button-primary"
        onClick={() => {
          window.history.go(0)
        }}
      >
        Tentar de novo
      </button>
    </Esqueleto>
  )
}
