import { defineConfig, mergeConfig } from 'vitest/config'

import viteConfig from './vite.config.ts'

// Piso de ramos por pasta (D20).
const piso = { branches: 80 }

export default mergeConfig(
  viteConfig,
  defineConfig({
    // O teste de paridade lê o DESIGN.md, na raiz do repo. Sem liberar a pasta, o Vite nega a leitura
    // quando a transformação do teste vem do cache ("Denied ID").
    server: { fs: { allow: ['..'] } },
    test: {
      environment: 'jsdom',
      restoreMocks: true,
      unstubGlobals: true,
      // Valores falsos: o teste não depende do .env da raiz.
      env: {
        VITE_OIDC_AUTHORITY: 'http://keycloak.test/realms/teste',
        VITE_OIDC_CLIENT_ID: 'cliente-teste',
        VITE_API_URL: 'http://api.test',
      },
      setupFiles: ['src/test-setup.ts'],
      // Sem isto o Vitest entrega CSS vazio, e o teste de paridade lê o tokens.css.
      css: { include: [/tokens\.css/] },
      coverage: {
        provider: 'v8',
        include: ['src/**/*.{ts,tsx}'],
        exclude: ['src/**/*.test.{ts,tsx}'],
        thresholds: { 'src/auth/**': piso, 'src/components/**': piso },
      },
    },
  }),
)
