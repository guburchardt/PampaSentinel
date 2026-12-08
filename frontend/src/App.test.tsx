import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, useLocation, useNavigate } from 'react-router'
import { describe, expect, test, vi } from 'vitest'

import { App } from './App'
import { ABAS } from './components/abas'

/** Mostra a rota e imita o Voltar do navegador sem mexer no foco. */
function Rota() {
  const navegar = useNavigate()
  return (
    <>
      <output data-testid="rota">{useLocation().pathname}</output>
      <button type="button" data-testid="voltar" onClick={() => void navegar(-1)} />
    </>
  )
}

const voltar = () => fireEvent.click(screen.getByTestId('voltar'))

const onSair = vi.fn()

function abrir(caminho: string) {
  render(
    <MemoryRouter initialEntries={[caminho]}>
      <App nomeUsuario="Maria Souza" onSair={onSair} />
      <Rota />
    </MemoryRouter>,
  )
}

const rota = () => screen.getByTestId('rota').textContent
const titulo = () => screen.getByRole('heading', { level: 1 }).textContent
const aba = (nome: string) => screen.getByRole('tab', { name: nome })
const selecionadas = () =>
  screen.getAllByRole('tab', { selected: true }).map((el) => el.textContent)

describe('rotas', () => {
  test.each(ABAS)('$rota mostra o título $rotulo e marca a aba', ({ rota: caminho, rotulo }) => {
    abrir(caminho)

    expect(titulo()).toBe(rotulo)
    expect(selecionadas()).toStrictEqual([rotulo])
    expect(screen.getByRole('tabpanel', { name: rotulo })).toBeTruthy()
  })

  test.each(['/', '/nao-existe'])('%s vai para a Visão geral', (caminho) => {
    abrir(caminho)

    expect(rota()).toBe('/visao-geral')
    expect(titulo()).toBe('Visão geral')
  })

  test('barra no fim do caminho não desmarca a aba', () => {
    abrir('/alertas/')

    expect(selecionadas()).toStrictEqual(['Alertas'])
    expect(aba('Alertas').tabIndex).toBe(0)
  })
})

describe('barra superior', () => {
  test('mostra o sistema, o usuário e o botão Sair', () => {
    abrir('/')

    const barra = screen.getByRole('banner')
    expect(barra.textContent).toContain('PampaSentinel')
    expect(barra.textContent).toContain('Maria Souza')

    fireEvent.click(screen.getByRole('button', { name: 'Sair' }))

    expect(onSair).toHaveBeenCalledOnce()
  })
})

describe('barra lateral por teclado', () => {
  test('é uma lista vertical de abas em que só a selecionada entra no Tab', () => {
    abrir('/alertas')

    expect(screen.getByRole('tablist').getAttribute('aria-orientation')).toBe('vertical')
    expect(screen.getAllByRole('tab').map((el) => el.tabIndex)).toStrictEqual([
      -1, 0, -1, -1, -1, -1,
    ])
    expect(screen.getByRole('tabpanel').tabIndex).toBe(0)
  })

  test.each([
    ['ArrowDown', '/alertas', 'Meteorologia'],
    ['ArrowRight', '/alertas', 'Meteorologia'],
    ['ArrowUp', '/alertas', 'Visão geral'],
    ['ArrowLeft', '/alertas', 'Visão geral'],
    ['ArrowUp', '/visao-geral', 'População e vulnerabilidade'],
    ['ArrowDown', '/populacao', 'Visão geral'],
    ['Home', '/hidrologia', 'Visão geral'],
    ['End', '/hidrologia', 'População e vulnerabilidade'],
  ])('%s a partir de %s foca e ativa %s', (key, inicio, destino) => {
    abrir(inicio)
    const atual = screen.getByRole('tab', { selected: true })
    atual.focus()

    fireEvent.keyDown(atual, { key })

    expect(document.activeElement).toBe(aba(destino))
    expect(selecionadas()).toStrictEqual([destino])
    expect(titulo()).toBe(destino)
  })

  test.each([
    { key: 'ArrowLeft', altKey: true },
    { key: 'Home', ctrlKey: true },
    { key: 'ArrowDown', metaKey: true },
    { key: 'a' },
  ])('deixa o atalho $key para o navegador', (tecla) => {
    abrir('/alertas')
    const atual = aba('Alertas')

    const seguiu = fireEvent.keyDown(atual, tecla)

    expect(seguiu).toBe(true)
    expect(rota()).toBe('/alertas')
  })

  test('Voltar com o foco na lista leva o foco à aba selecionada', () => {
    abrir('/alertas')
    aba('Alertas').focus()
    fireEvent.keyDown(aba('Alertas'), { key: 'ArrowDown' })

    voltar()

    expect(selecionadas()).toStrictEqual(['Alertas'])
    expect(document.activeElement).toBe(aba('Alertas'))
  })

  test('Voltar com o foco fora da lista não rouba o foco', () => {
    abrir('/alertas')
    fireEvent.click(aba('Meteorologia'))
    const sair = screen.getByRole('button', { name: 'Sair' })
    sair.focus()

    voltar()

    expect(selecionadas()).toStrictEqual(['Alertas'])
    expect(document.activeElement).toBe(sair)
  })

  test('clique troca a aba', () => {
    abrir('/')

    fireEvent.click(aba('Ocorrências'))

    expect(rota()).toBe('/ocorrencias')
  })
})
