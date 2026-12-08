/** Variáveis declaradas num CSS, para os testes de paridade dos tokens. */
export function variaveisCss(css: string): Record<string, string> {
  const declaracoes = css.matchAll(/^\s*(--[\w-]+):\s*([^;]+);/gm)
  return Object.fromEntries([...declaracoes].map(([, nome = '', valor = '']) => [nome, valor.trim()]))
}
