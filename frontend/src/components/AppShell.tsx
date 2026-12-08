import { matchPath, Outlet, useLocation } from 'react-router'

import { ABAS, idDaAba } from './abas'
import { SideNav } from './SideNav'
import './shell.css'

const PAINEL = 'painel'

type Props = { nomeUsuario: string; onSair: () => void }

export function AppShell({ nomeUsuario, onSair }: Props) {
  const { pathname } = useLocation()
  // matchPath aceita barra no fim, como o roteador: sem isto nenhuma aba entraria no Tab.
  const selecionada = ABAS.findIndex(({ rota }) => matchPath(rota, pathname))
  const aba = ABAS[selecionada]

  return (
    <div className="app-shell">
      <div className="flag-stripe" aria-hidden="true" />
      <header className="top-bar">
        <span className="top-bar-sistema">PampaSentinel</span>
        <span className="top-bar-usuario">{nomeUsuario}</span>
        <button type="button" className="button-ghost" onClick={onSair}>
          Sair
        </button>
      </header>
      <SideNav selecionada={selecionada} painel={PAINEL} />
      <main className="conteudo">
        <div
          id={PAINEL}
          role="tabpanel"
          aria-labelledby={aba && idDaAba(aba.rota)}
          tabIndex={0}
          className="painel"
        >
          <Outlet />
        </div>
      </main>
    </div>
  )
}
