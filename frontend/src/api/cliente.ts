import { exigirEnv } from '../env'

export async function buscarNome(token: string, sinal: AbortSignal): Promise<string> {
  const resposta = await fetch(`${exigirEnv('VITE_API_URL')}/api/me`, {
    headers: { Authorization: `Bearer ${token}` },
    signal: sinal,
  })
  if (!resposta.ok) throw new Error(`GET /api/me respondeu ${String(resposta.status)}`)
  const eu = (await resposta.json()) as { nome: string }
  return eu.nome
}
