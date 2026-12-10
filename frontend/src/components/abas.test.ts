import { expect, test } from 'vitest'

import { ABAS } from './abas'

test('são as 6 abas do contrato, com rótulo e rota na ordem', () => {
  expect(ABAS.map(({ rotulo, rota }) => [rotulo, rota])).toStrictEqual([
    ['Visão geral', '/visao-geral'],
    ['Alertas', '/alertas'],
    ['Meteorologia', '/meteorologia'],
    ['Hidrologia', '/hidrologia'],
    ['Ocorrências', '/ocorrencias'],
    ['População e vulnerabilidade', '/populacao'],
  ])
})
