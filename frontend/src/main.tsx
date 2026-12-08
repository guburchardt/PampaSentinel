import '@fontsource/ibm-plex-sans/latin-300.css'
import '@fontsource/ibm-plex-sans/latin-400.css'
import '@fontsource/ibm-plex-sans/latin-600.css'
import '@fontsource/ibm-plex-mono/latin-400.css'
import './styles/tokens.css'
import './styles/base.css'

import { UserManager } from 'oidc-client-ts'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'

import { App } from './App'
import { configuracaoOidc } from './auth/oidc'
import { Sessao } from './auth/Sessao'

const raiz = document.getElementById('root')
if (!raiz) throw new Error('index.html sem o elemento #root')

const gestor = new UserManager(configuracaoOidc())

createRoot(raiz).render(
  <StrictMode>
    <BrowserRouter>
      <Sessao gestor={gestor}>
        {({ nome, sair }) => <App nomeUsuario={nome} onSair={sair} />}
      </Sessao>
    </BrowserRouter>
  </StrictMode>,
)
