// Capturas para el README (no es un test): CAPTURAS=1 E2E_URL=... npx playwright test capturas
import { test } from '@playwright/test'

// [sección, archivo, texto que tiene que verse antes de la foto]
const SHOTS: [string, string, string][] = [
  ['home', 'inicio', 'Tienes invertido'],
  ['portfolios', 'carteras', 'Qué esperar:'],
  ['tax', 'impuestos', 'Si vendieras hoy'],
  ['expenses', 'gastos', 'Por categoría'],
  ['planning', 'objetivos', 'Objetivos de ahorro'],
]

test('capturas', async ({ page, isMobile }) => {
  test.skip(!process.env.CAPTURAS, 'solo cuando se piden')
  await page.goto('/#home')
  await page.getByRole('button', { name: 'Entrar como invitado' }).click()
  for (const [hash, name, ready] of SHOTS) {
    await page.goto(`/#${hash}`)
    await page.getByText(ready).first().waitFor({ timeout: 30_000 })
    await page.waitForTimeout(1500) // gráficos
    await page.screenshot({ path: `../docs/img/${name}${isMobile ? '-movil' : ''}.png` })
  }
})
