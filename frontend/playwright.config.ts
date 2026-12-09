// Tests de pantallas (de principio a fin) contra la demo: datos inventados, sin contraseña.
// Local:  E2E_URL=http://localhost:5174 npx playwright test
// CI:     contra el contenedor de Docker en http://localhost:8000
import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  timeout: 60_000,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? 'github' : 'list',
  use: {
    baseURL: process.env.E2E_URL ?? 'http://localhost:8000',
    locale: 'es-ES',
    trace: 'retain-on-failure',
  },
  // En el PC se usa el Chrome instalado; en GitHub, el Chromium de Playwright.
  projects: [
    { name: 'ordenador', use: { ...devices['Desktop Chrome'], channel: process.env.CI ? undefined : 'chrome' } },
    { name: 'movil', use: { ...devices['Pixel 7'], channel: process.env.CI ? undefined : 'chrome' } },
  ],
})
