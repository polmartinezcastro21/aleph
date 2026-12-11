import { expect, test, type Page } from '@playwright/test'

async function enterDemo(page: Page, hash = 'home') {
  await page.goto(`/#${hash}`)
  await page.getByRole('button', { name: 'Entrar como invitado' }).click()
  await expect(page.locator('main.app')).toBeVisible()
}

async function goTo(page: Page, isMobile: boolean, section: string) {
  if (isMobile) {
    const bottom = page.getByRole('navigation', { name: 'Secciones principales' })
    const link = bottom.getByRole('link', { name: section })
    if (await link.count()) await link.click()
    else {
      await bottom.getByRole('button', { name: /Más/ }).click()
      await page.getByRole('dialog', { name: 'Todas las secciones' }).getByRole('link', { name: section }).click()
    }
  } else {
    await page.getByRole('navigation', { name: 'Secciones' }).getByRole('link', { name: section }).click()
  }
}

test('inicio con el patrimonio y los apartados', async ({ page }) => {
  await enterDemo(page)
  await expect(page.getByText('Tienes invertido')).toBeVisible()
  await expect(page.locator('.hero-number')).toContainText('€')
  await expect(page.getByRole('heading', { name: 'Objetivos' })).toBeVisible()
})

test('carteras: cifras, riesgo y carteras modelo', async ({ page, isMobile }) => {
  await enterDemo(page)
  await goTo(page, isMobile, 'Carteras')
  await expect(page.getByText('Valor actual')).toBeVisible()
  await expect(page.getByText('Riesgo (volatilidad)')).toBeVisible()
  await expect(page.getByText('Qué esperar:')).toBeVisible()
})

test('impuestos: la regla de los dos meses en 2024', async ({ page, isMobile }) => {
  await enterDemo(page)
  await goTo(page, isMobile, 'Impuestos')
  await page.getByRole('button', { name: '2024' }).click()
  await expect(page.getByRole('heading', { name: 'Ventas de 2024' })).toBeVisible()
  await expect(page.getByText(/aplazados/).first()).toBeVisible()
})

test('gastos: resumen del mes y categorías', async ({ page, isMobile }) => {
  await enterDemo(page)
  await goTo(page, isMobile, 'Gastos')
  await expect(page.getByText('Ahorro del mes')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Por categoría' })).toBeVisible()
})

test('objetivos: crear uno y verlo', async ({ page, isMobile }, info) => {
  const name = `Viaje ${info.project.name} ${Date.now()}`
  await enterDemo(page)
  await goTo(page, isMobile, 'Objetivos y plan')
  await page.getByRole('button', { name: 'Nuevo objetivo' }).click()
  await page.getByPlaceholder('Entrada del piso').fill(name)
  await page.getByLabel('Cantidad (€)').fill('500000')
  await page.getByLabel('Para cuándo').fill('2029-06-01')
  await page.getByRole('button', { name: 'Crear objetivo' }).click()
  const goal = page.locator('article.goal', { has: page.getByRole('heading', { name }) })
  await expect(goal).toBeVisible()
  await expect(goal.getByText(/al mes/).first()).toBeVisible()
  await goal.getByRole('button', { name: 'Borrar' }).click() // deja la demo como estaba
  await expect(goal).toHaveCount(0)
})

test('el asistente se abre (sin IA en el servidor, lo avisa)', async ({ page }) => {
  await enterDemo(page)
  await page.getByRole('button', { name: 'Preguntar' }).click()
  await expect(page.getByRole('complementary', { name: 'Asistente' })).toBeVisible()
})

test('en el móvil nada se sale de la pantalla', async ({ page, isMobile }) => {
  test.skip(!isMobile, 'solo en el móvil')
  await enterDemo(page)
  for (const section of ['Carteras', 'Gastos', 'Impuestos']) {
    await goTo(page, true, section)
    await page.waitForTimeout(800)
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
    expect(overflow, `${section} se sale ${overflow}px`).toBeLessThanOrEqual(1)
  }
})
