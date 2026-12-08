// Provas do QA para o CA-6 que o E2E do frontend não cobre. Precisa de front (5173), API (8040) e Keycloak (8190).
// Rodar: cd frontend && NODE_PATH=$PWD/node_modules pnpm exec playwright test -c ../qa/ca-6-extra.config.cjs
const { tmpdir } = require('node:os')
const { join } = require('node:path')
const { defineConfig } = require('@playwright/test')

process.loadEnvFile(join(__dirname, '..', '.env'))

module.exports = defineConfig({
  testDir: __dirname,
  testMatch: 'ca-6-extra.spec.cjs',
  outputDir: join(tmpdir(), 'qa-ca6-resultados'),
  workers: 1,
  reporter: 'list',
  timeout: 60_000,
  // Nunca ligue o trace: ele grava a senha digitada.
  use: { baseURL: 'http://localhost:5173', locale: 'pt-BR', trace: 'off' },
})
