// CA-6, conta sem nome: precisa de front (5173), API de teste (QA_API_PORT, 8140) e Keycloak (8190) DE TESTE.
// Rodar por qa/ca-6-nome-vazio.sh (ele sobe a API de teste e aponta o Keycloak).
const { tmpdir } = require('node:os')
const { join } = require('node:path')
const { defineConfig } = require('@playwright/test')

process.loadEnvFile(join(__dirname, '..', '.env'))

module.exports = defineConfig({
  testDir: __dirname,
  testMatch: 'ca-6-nome-vazio.spec.cjs',
  outputDir: join(tmpdir(), 'qa-ca6-nome-vazio-resultados'),
  workers: 1,
  reporter: 'list',
  timeout: 90_000,
  // Nunca ligue o trace: ele grava a senha digitada.
  use: { baseURL: 'http://localhost:5173', locale: 'pt-BR', trace: 'off' },
})
