import { expect, test } from '@playwright/test'

const FORBIDDEN_JARGON = /\b(LLM|PII|DB|schema|token|TTL)\b/i

test.describe('Consent Record gate and role-based auth', () => {
  test('guest bootstraps session, hits 428 before consent, accepts Consent Record, and stays unlocked across reload', async ({
    page,
  }) => {
    await page.goto('/', { waitUntil: 'domcontentloaded' })
    await expect(
      page.getByRole('region', { name: /before you begin/i }),
    ).toHaveCount(0)

    await page.goto('/discover', { waitUntil: 'domcontentloaded' })

    const gate = page.getByRole('region', { name: /before you begin/i })
    await expect(gate).toBeVisible()

    const gateText = await gate.innerText()
    expect(gateText).not.toMatch(FORBIDDEN_JARGON)

    // Verify guest session cookie was bootstrapped and consent-protected endpoint returns 428
    const meBefore = await page.request.get('/api/me')
    expect(meBefore.status()).toBe(200)
    const meBeforeBody = await meBefore.json()
    expect(meBeforeBody.kind).toBe('guest')
    expect(meBeforeBody.consent.isAccepted).toBe(false)

    const blockedResponse = await page.request.get('/api/consent/verify')
    expect(blockedResponse.status()).toBe(428)

    // Accept both plain-English acknowledgements
    const checkboxes = gate.getByRole('checkbox')
    await expect(checkboxes).toHaveCount(2)
    await checkboxes.nth(0).check()
    await checkboxes.nth(1).check()

    await gate
      .getByRole('button', { name: /i understand and continue/i })
      .click()

    await expect(gate).toBeHidden()

    // Backend consent-protected endpoint is now unlocked
    const unlockedResponse = await page.request.get('/api/consent/verify')
    expect(unlockedResponse.status()).toBe(200)
    const unlockedBody = await unlockedResponse.json()
    expect(unlockedBody.status).toBe('accepted')
    expect(unlockedBody.kind).toBe('guest')

    // Reloading does not re-prompt the Consent Record gate
    await Promise.all([
      page.waitForResponse(
        (res) => res.url().endsWith('/api/me') && res.status() === 200,
      ),
      page.reload({ waitUntil: 'domcontentloaded' }),
    ])
    await expect(gate).toBeHidden()
  })

  test('signed-in Patient via TestHeaderAuthVerifier can accept consent, view Saved History, and is blocked from admin and clinical routes', async ({
    browser,
  }) => {
    const clerkUserId = `e2e_patient_${Date.now()}`
    const context = await browser.newContext({
      extraHTTPHeaders: {
        'X-Test-Clerk-User-Id': clerkUserId,
      },
    })

    try {
      const page = await context.newPage()
      await page.goto('/discover', { waitUntil: 'domcontentloaded' })

      await expect(page.getByTestId('user-role-badge')).toHaveText('Patient')
      await expect(
        page.getByRole('link', { name: /saved history/i }),
      ).toBeVisible()
      await expect(
        page.getByRole('link', { name: /catalog admin/i }),
      ).toHaveCount(0)
      await expect(
        page.getByRole('link', { name: /clinical review/i }),
      ).toHaveCount(0)

      // Consent gate is enforced for newly signed-in Patient
      const blocked = await page.request.get('/api/consent/verify')
      expect(blocked.status()).toBe(428)

      const gate = page.getByRole('region', { name: /before you begin/i })
      await expect(gate).toBeVisible()
      await gate.getByRole('checkbox').nth(0).check()
      await gate.getByRole('checkbox').nth(1).check()
      await gate
        .getByRole('button', { name: /i understand and continue/i })
        .click()
      await expect(gate).toBeHidden()

      const unlocked = await page.request.get('/api/consent/verify')
      expect(unlocked.status()).toBe(200)

      // Saved History is accessible to signed-in Patient
      await page.getByRole('link', { name: /saved history/i }).click()
      await expect(
        page.getByRole('heading', { name: 'Saved History', level: 1 }),
      ).toBeVisible()

      // Unauthorized staff routes are blocked
      await page.goto('/admin/catalog', { waitUntil: 'domcontentloaded' })
      await expect(page.getByText(/access restricted/i)).toBeVisible()
      await expect(page.getByText('Pending Updates Queue')).toHaveCount(0)

      await page.goto('/clinical/review', { waitUntil: 'domcontentloaded' })
      await expect(page.getByText(/access restricted/i)).toBeVisible()
      await expect(
        page.getByText('Clinical Guidance Review Queue'),
      ).toHaveCount(0)
    } finally {
      await context.close()
    }
  })

  test('guest cannot access /admin/catalog, /clinical/review, or /history', async ({
    page,
  }) => {
    await page.goto('/admin/catalog', { waitUntil: 'domcontentloaded' })
    await expect(page.getByText(/access restricted/i)).toBeVisible()

    await page.goto('/clinical/review', { waitUntil: 'domcontentloaded' })
    await expect(page.getByText(/access restricted/i)).toBeVisible()

    await page.goto('/history', { waitUntil: 'domcontentloaded' })
    await expect(page.getByText(/sign in required/i)).toBeVisible()
  })
})
