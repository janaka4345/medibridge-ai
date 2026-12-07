import { expect, test } from '@playwright/test'

const FORBIDDEN_JARGON = /\b(LLM|PII|DB|schema|token|TTL|CRUD)\b/i

test.describe('Discovery routine flow', () => {
  test('guest completes routine discovery, edits health summary, views shortlist, and opens external redirect modal', async ({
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

    // Submit a routine symptom message in Colombo
    const messageInput = page.getByLabel(/describe your symptoms/i)
    await expect(messageInput).toBeEnabled()
    await messageInput.fill(
      'I have had mild palpitations in Colombo for 3 days',
    )
    await page.getByRole('button', { name: /^send$/i }).click()

    // Verify health summary, specialty chips, and hydrated doctor shortlist appear
    const healthSummary = page.getByTestId('health-summary-card')
    await expect(healthSummary.getByText('Palpitations')).toBeVisible()
    await expect(
      page.getByRole('group', { name: /suggested specialties/i }),
    ).toBeVisible()

    const doctorCards = page.getByTestId('discovery-doctor-card')
    await expect(doctorCards.first()).toBeVisible()
    await expect(
      doctorCards.getByRole('heading', { name: 'Dr. Ruwan Jayawardena' }),
    ).toBeVisible()

    // Zero engineering jargon across the workspace
    const bodyText = await page.locator('main').innerText()
    expect(bodyText).not.toMatch(FORBIDDEN_JARGON)

    // Edit Structured Intake health summary (add symptom -> triggers PATCH /intake)
    const patchPromise = page.waitForResponse(
      (res) =>
        res.url().includes('/api/discovery/threads/') &&
        res.url().endsWith('/intake') &&
        res.request().method() === 'PATCH',
    )
    const addSymptomInput = healthSummary.getByPlaceholder(/add symptom/i)
    await addSymptomInput.fill('dizziness')
    await healthSummary.getByRole('button', { name: /add symptom/i }).click()

    const patchResp = await patchPromise
    expect(patchResp.status()).toBe(200)
    await expect(healthSummary.getByText('Dizziness')).toBeVisible()

    // Open External Redirect Modal from a shortlist card
    await doctorCards
      .first()
      .getByRole('button', { name: /book on hospital site/i })
      .first()
      .click()

    const dialog = page.getByRole('dialog', { name: /leaving medibridge ai/i })
    await expect(dialog).toBeVisible()
    const dialogText = await dialog.innerText()
    expect(dialogText).not.toMatch(FORBIDDEN_JARGON)
    expect(dialogText).toMatch(/does not book appointments/i)

    await dialog
      .getByRole('button', { name: /stay on medibridge ai/i })
      .click()
    await expect(dialog).toBeHidden()
  })
})
