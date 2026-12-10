import { defineConfig, devices } from '@playwright/test'

// Só o que se usa do Node, declarado aqui: o projeto não instala @types/node.
declare const process: { loadEnvFile: (caminho: URL) => void }

// Usuário e senha de dev vêm do .env da raiz (D19).
process.loadEnvFile(new URL('../.env', import.meta.url))

/**
 * E2E do CA-6. Precisa do Keycloak do compose no ar; o teste @api precisa também da API na 8040.
 * Primeira vez na máquina: `pnpm exec playwright install chromium`.
 */
export default defineConfig({
  testDir: 'e2e',
  testMatch: '**/*.e2e.ts',
  outputDir: 'e2e/.resultados',
  // Um usuário de dev só, com proteção de força bruta no realm.
  workers: 1,
  reporter: 'list',
  // Nunca ligue o trace: ele grava a senha digitada.
  use: { baseURL: 'http://localhost:5173', locale: 'pt-BR', trace: 'off' },
  projects: [{ name: 'chromium', use: devices['Desktop Chrome'] }],
  webServer: { command: 'pnpm dev', url: 'http://localhost:5173', reuseExistingServer: true },
})
