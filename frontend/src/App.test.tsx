import { render, screen } from '@testing-library/react'
import { expect, test } from 'vitest'

import { App } from './App'

test('mostra o nome do sistema', () => {
  render(<App />)

  expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('PampaSentinel')
})
