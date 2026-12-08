import '../components/shell.css'
import './erroDeLogin.css'

/** O serviço de login não respondeu (P-5). Recarregar a página repete o fluxo do começo. */
export function ErroDeLogin() {
  return (
    <div className="app-shell">
      <div className="flag-stripe" aria-hidden="true" />
      <header className="top-bar">
        <span className="top-bar-sistema">PampaSentinel</span>
      </header>
      <main className="erro-login">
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
      </main>
    </div>
  )
}
