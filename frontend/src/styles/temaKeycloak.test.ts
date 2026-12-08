import { describe, expect, test } from 'vitest'

import estilos from '../../../infra/keycloak/themes/pampasentinel/login/resources/css/pampasentinel.css?raw'
import doTema from '../../../infra/keycloak/themes/pampasentinel/login/resources/css/tokens.css?raw'
import iconeDoTema from '../../../infra/keycloak/themes/pampasentinel/login/resources/img/favicon.svg?raw'
import iconeDoApp from '../../public/favicon.svg?raw'
import doFront from './tokens.css?raw'
import { variaveisCss } from './variaveisCss'

const front = variaveisCss(doFront)

/** Só o que está dentro das chaves: seletor como #kc-login não é valor. */
const declaracoes = [...estilos.matchAll(/\{([^{}]*)\}/g)].map(([, corpo]) => corpo).join('\n')

describe('tema de login do Keycloak', () => {
  test('tem as mesmas variáveis e valores do tokens.css do front', () => {
    expect(Object.keys(front).length).toBeGreaterThan(60)
    expect(
      variaveisCss(doTema),
      'Tema desatualizado. Rode na raiz: cp frontend/src/styles/tokens.css infra/keycloak/themes/pampasentinel/login/resources/css/tokens.css',
    ).toStrictEqual(front)
  })

  test('o favicon do tema é o do app, no verde de ação', () => {
    expect(iconeDoTema).toBe(iconeDoApp)
    expect(/<rect[^>]*fill="([^"]+)"/.exec(iconeDoApp)?.[1]).toBe(front['--color-primary'])
  })

  test('não escreve cor à mão', () => {
    expect(declaracoes).not.toBe('')
    expect(declaracoes.match(/#[0-9a-f]{3,8}\b|\b(rgba?|hsla?)\(|\b(white|black)\b(?!-)/gi)).toBeNull()
  })

  test('propriedade de cor só recebe token (sem cor nomeada nem função de cor)', () => {
    const permitidas = new Set(['linear-gradient', 'calc', 'to', 'right', 'left', 'top', 'bottom', 'transparent',
      'inherit', 'currentcolor', 'none', 'important', 'px', 'rem', 'em', 'deg'])
    const propriedadeDeCor = /^\s*([\w-]*(?:color|background|fill|stroke)[\w-]*)\s*:\s*([^;]+)/gim
    const intrusas = [...declaracoes.matchAll(propriedadeDeCor)].flatMap(([, propriedade = '', valor = '']) =>
      (valor.replace(/var\(--[\w-]+\)/g, '').match(/[a-z][\w-]*/gi) ?? [])
        .filter((palavra) => !permitidas.has(palavra.toLowerCase()))
        .map((palavra) => `${propriedade}: ${palavra}`),
    )

    expect(intrusas).toStrictEqual([])
  })

  test('borda, contorno e sombra também só recebem token', () => {
    const permitidas = new Set(['solid', 'dashed', 'dotted', 'double', 'inset', 'none', 'calc', 'important', 'px',
      'rem', 'em', 'auto', 'transparent', 'currentcolor', 'inherit'])
    const comCor = /^\s*([\w-]*(?:border|outline|shadow)[\w-]*)\s*:\s*([^;]+)/gim
    const intrusas = [...declaracoes.matchAll(comCor)].flatMap(([, propriedade = '', valor = '']) =>
      (valor.replace(/var\(--[\w-]+\)/g, '').match(/[a-z][\w-]*/gi) ?? [])
        .filter((palavra) => !permitidas.has(palavra.toLowerCase()))
        .map((palavra) => `${propriedade}: ${palavra}`),
    )

    expect(intrusas).toStrictEqual([])
  })

  test('só usa variáveis de token que existem no tokens.css', () => {
    const usos = estilos.matchAll(/var\((--(?:color|space|type|tracking|radius|font)-[\w-]+)/g)
    const usadas = [...new Set([...usos].map(([, nome = '']) => nome))]

    expect(usadas).toContain('--color-primary')
    expect(usadas.filter((nome) => !(nome in front))).toStrictEqual([])
  })
})
