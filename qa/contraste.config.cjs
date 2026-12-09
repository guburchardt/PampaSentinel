// Contraste WCAG AA medido no navegador (app e login do Keycloak, 1440 e 360 px). Precisa de front (5173), API (8040) e Keycloak (8190).
// Rodar: cd frontend && NODE_PATH=$PWD/node_modules pnpm exec playwright test -c ../qa/contraste.config.cjs
const { tmpdir } = require('node:os')
const { join } = require('node:path')
const { defineConfig } = require('@playwright/test')

process.loadEnvFile(join(__dirname, '..', '.env'))

module.exports = defineConfig({
  testDir: __dirname,
  testMatch: 'contraste.spec.cjs',
  outputDir: join(tmpdir(), 'qa-contraste-resultados'),
  workers: 1,
  reporter: 'list',
  timeout: 90_000,
  // Nunca ligue o trace: ele grava a senha digitada.
  use: { baseURL: 'http://localhost:5173', locale: 'pt-BR', trace: 'off' },
})
