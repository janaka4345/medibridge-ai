import { expect, test } from '@playwright/test'

const FORBIDDEN_JARGON = /\b(LLM|PII|DB|schema|token|TTL|CRUD)\b/i

test.describe('Discovery degraded fallback', () => {
  test('simulated provider failure shows plain-English degraded banner and hands off to manual directory search', async ({
    browser,
  }) => {
    const context = await browser.newContext({
      extraHTTPHeaders: {
        'X-Test-Simulate-Provider-Failure': '1',
      },
    })

    try {
      const page = await context.newPage()
      await page.goto('/discover', { waitUntil: 'domcontentloaded' })

      // Accept guest Consent Record gate
      const gate = page.getByRole('region', { name: /before you begin/i })
      await expect(gate).toBeVisible()
      const checkboxes = gate.getByRole('checkbox')
      await checkboxes.nth(0).check()
      await checkboxes.nth(1).check()
      await gate
        .getByRole('button', { name: /i understand and continue/i })
        .click()
      await expect(gate).toBeHidden()

      // Send a routine message while provider failure is simulated
      const messageInput = page.getByLabel(/describe your symptoms/i)
      await expect(messageInput).toBeEnabled()
      await messageInput.fill('I have mild palpitations in Colombo')
      await page.getByRole('button', { name: /^send$/i }).click()

      // Degraded banner appears with plain-English notice and 1-click directory handoff
      const banner = page.getByTestId('degraded-banner')
      await expect(banner).toBeVisible()
      const bannerText = await banner.innerText()
      expect(bannerText).not.toMatch(FORBIDDEN_JARGON)
      expect(bannerText).toMatch(/temporarily unavailable/i)

      await banner
        .getByRole('link', { name: /search doctor directory/i })
        .click()

      // Arrives on Manual Directory and can search seeded doctors
      await expect(
        page.getByRole('heading', {
          name: /doctor & hospital directory/i,
          level: 1,
        }),
      ).toBeVisible()
      await page.getByLabel(/specialty/i).selectOption('cardiology')
      await page.getByLabel(/district/i).selectOption('Colombo')
      await expect(page.getByText('Dr. Ruwan Jayawardena')).toBeVisible()
    } finally {
      await context.close()
    }
  })
})
