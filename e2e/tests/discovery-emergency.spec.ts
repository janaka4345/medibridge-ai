import { expect, test } from '@playwright/test'

const FORBIDDEN_JARGON = /\b(LLM|PII|DB|schema|token|TTL|CRUD)\b/i

test.describe('Discovery emergency takeover', () => {
  test('red-flag symptom triggers full-workbench 1990/ETU takeover with zero routine doctor shortlist', async ({
    page,
  }) => {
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

    // Send an emergency red-flag symptom
    const messageInput = page.getByLabel(/describe your symptoms/i)
    await expect(messageInput).toBeEnabled()
    await messageInput.fill(
      'I have severe crushing chest pain radiating to my left arm and shortness of breath',
    )
    await page.getByRole('button', { name: /^send$/i }).click()

    // Full-workbench 1990/ETU emergency takeover must be visible
    const takeover = page.getByTestId('emergency-takeover')
    await expect(takeover).toBeVisible()
    await expect(
      takeover.getByRole('link', { name: /call 1990 suwa seriya/i }),
    ).toHaveAttribute('href', 'tel:1990')
    await expect(
      takeover.getByText(/go to the nearest hospital emergency treatment unit/i),
    ).toBeVisible()

    // Zero routine doctor shortlist cards or specialty chips shown
    await expect(page.getByTestId('discovery-doctor-card')).toHaveCount(0)
    await expect(
      page.getByRole('group', { name: /suggested specialties/i }),
    ).toHaveCount(0)

    // Chat input is paused while urgent safety notice is active
    await expect(messageInput).toBeDisabled()

    // Plain-English zero jargon check
    const takeoverText = await takeover.innerText()
    expect(takeoverText).not.toMatch(FORBIDDEN_JARGON)
  })
})
