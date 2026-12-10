type Variavel = 'VITE_OIDC_AUTHORITY' | 'VITE_OIDC_CLIENT_ID' | 'VITE_API_URL'

export function exigirEnv(nome: Variavel): string {
  const valor = import.meta.env[nome]
  if (!valor) throw new Error(`${nome} ausente no .env da raiz`)
  return valor
}
