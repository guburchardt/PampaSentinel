import { cleanup } from '@testing-library/react'
import { afterEach } from 'vitest'

// Sem globals do Vitest, a Testing Library não se limpa sozinha.
afterEach(cleanup)
