import { Navigate, Route, Routes } from 'react-router'

import { ABAS } from './components/abas'
import { AppShell } from './components/AppShell'
import { PaginaVazia } from './pages/PaginaVazia'

// Provisório até o login (R1-B3): o nome virá de /api/me e o Sair encerrará a sessão.
const NOME_PROVISORIO = 'Usuário de exemplo'
const sairProvisorio = () => undefined

export function App() {
  return (
    <Routes>
      <Route element={<AppShell nomeUsuario={NOME_PROVISORIO} onSair={sairProvisorio} />}>
        {ABAS.map(({ rota, rotulo }) => (
          <Route key={rota} path={rota} element={<PaginaVazia titulo={rotulo} />} />
        ))}
      </Route>
      <Route path="*" element={<Navigate to={ABAS[0].rota} replace />} />
    </Routes>
  )
}
