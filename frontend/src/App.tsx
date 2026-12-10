import { Navigate, Route, Routes } from 'react-router'

import { ABAS } from './components/abas'
import { AppShell } from './components/AppShell'
import { PaginaVazia } from './pages/PaginaVazia'

export function App({ nomeUsuario, onSair }: { nomeUsuario: string; onSair: () => void }) {
  return (
    <Routes>
      <Route element={<AppShell nomeUsuario={nomeUsuario} onSair={onSair} />}>
        {ABAS.map(({ rota, rotulo }) => (
          <Route key={rota} path={rota} element={<PaginaVazia titulo={rotulo} />} />
        ))}
      </Route>
      <Route path="*" element={<Navigate to={ABAS[0].rota} replace />} />
    </Routes>
  )
}
