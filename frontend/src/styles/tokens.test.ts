import { describe, expect, test } from 'vitest'

import design from '../../../DESIGN.md?raw'
import css from './tokens.css?raw'

type Grupo = Record<string, string>

const frontmatter = design.split(/^---$/m)[1] ?? ''

const semAspas = (valor: string) => valor.trim().replace(/^"(.*)"$/, '$1')

/** Pares "chave: valor" de um bloco do frontmatter, no recuo pedido. */
function pares(bloco: string, recuo: number): Grupo {
  const linha = new RegExp(`^ {${String(recuo)}}([\\w-]+): (.+)$`, 'gm')
  return Object.fromEntries([...bloco.matchAll(linha)].map(([, c = '', v = '']) => [c, semAspas(v)]))
}

function secao(nome: string): string {
  return new RegExp(`^${nome}:\\n((?: .*\\n)+)`, 'm').exec(frontmatter)?.[1] ?? ''
}

function tipografia(): Record<string, Grupo> {
  const blocos = secao('typography').matchAll(/^ {2}([\w-]+):\n((?: {4}.*\n)+)/gm)
  return Object.fromEntries([...blocos].map(([, nome = '', bloco = '']) => [nome, pares(bloco, 4)]))
}

const FAMILIAS: Grupo = {
  'IBM Plex Sans': 'var(--font-sans)',
  'IBM Plex Mono': 'var(--font-mono)',
}

function variaveisEsperadas(): Grupo {
  const prefixados = (prefixo: string, grupo: Grupo) =>
    Object.entries(grupo).map(([nome, valor]) => [`--${prefixo}-${nome}`, valor])

  const tipos = Object.entries(tipografia()).flatMap(([nome, t]) => {
    const familia = FAMILIAS[t.fontFamily ?? ''] ?? 'família desconhecida'
    const fonte = `${t.fontWeight ?? ''} ${t.fontSize ?? ''}/${t.lineHeight ?? ''} ${familia}`
    return [
      [`--type-${nome}`, fonte],
      [`--tracking-${nome}`, t.letterSpacing ?? ''],
    ]
  })

  return Object.fromEntries([
    ...prefixados('color', pares(secao('colors'), 2)),
    ...prefixados('radius', pares(secao('rounded'), 2)),
    ...prefixados('space', pares(secao('spacing'), 2)),
    ...tipos,
  ]) as Grupo
}

const declaradas: Grupo = Object.fromEntries(
  [...css.matchAll(/^\s*(--[\w-]+):\s*([^;]+);/gm)].map(([, c = '', v = '']) => [c, v.trim()]),
)

describe('tokens.css', () => {
  test('o frontmatter do DESIGN.md foi lido por inteiro', () => {
    expect(Object.keys(pares(secao('colors'), 2))).toHaveLength(32)
    expect(Object.keys(tipografia())).toHaveLength(10)
    expect(Object.keys(pares(secao('rounded'), 2))).toHaveLength(4)
    expect(Object.keys(pares(secao('spacing'), 2))).toHaveLength(7)
  })

  test('declara os mesmos tokens e valores do DESIGN.md, sem sobra', () => {
    const { '--font-sans': sans, '--font-mono': mono, ...tokens } = declaradas

    expect(tokens).toStrictEqual(variaveisEsperadas())
    expect(sans).toMatch(/^'IBM Plex Sans',/)
    expect(mono).toMatch(/^'IBM Plex Mono',/)
  })
})
