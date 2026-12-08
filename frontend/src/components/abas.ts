export const ABAS = [
  { rotulo: 'Visão geral', rota: '/visao-geral' },
  { rotulo: 'Alertas', rota: '/alertas' },
  { rotulo: 'Meteorologia', rota: '/meteorologia' },
  { rotulo: 'Hidrologia', rota: '/hidrologia' },
  { rotulo: 'Ocorrências', rota: '/ocorrencias' },
  { rotulo: 'População e vulnerabilidade', rota: '/populacao' },
] as const

export const idDaAba = (rota: string) => `aba-${rota.slice(1)}`
