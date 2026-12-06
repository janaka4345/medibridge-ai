import { expect, test } from '@playwright/test'

const FORBIDDEN_JARGON = /\b(LLM|PII|DB|schema|token|TTL|CRUD)\b/i

test.describe('Manual Directory, External Redirect Modal, and Catalog Admin CRUD', () => {
  test('filters seeded doctors by specialty and district, shows badge hierarchy & stale schedule warning, and opens plain-English external redirect modal', async ({
    page,
  }) => {
    await page.goto('/directory', { waitUntil: 'domcontentloaded' })

    // Dismiss guest consent gate if shown
    const gate = page.getByRole('region', { name: /before you begin/i })
    if (await gate.isVisible().catch(() => false)) {
      const checkboxes = gate.getByRole('checkbox')
      await checkboxes.nth(0).check()
      await checkboxes.nth(1).check()
      await gate
        .getByRole('button', { name: /i understand and continue/i })
        .click()
      await expect(gate).toBeHidden()
    }

    await expect(
      page.getByRole('heading', {
        name: /doctor & hospital directory/i,
        level: 1,
      }),
    ).toBeVisible()

    // Filter by Cardiology + Colombo
    await page.getByLabel(/specialty/i).selectOption('cardiology')
    await page.getByLabel(/district/i).selectOption('Colombo')

    await expect(page.getByText('Dr. Ruwan Jayawardena')).toBeVisible()
    await expect(page.getByText('Dr. Kasun Bandara')).toBeVisible()

    // Verify badge hierarchy and stale schedule notice (>30 days)
    await expect(page.getByText('Verified Specialist (SLMC)').first()).toBeVisible()
    await expect(
      page.getByText(/unverified — sourced from ninewells hospital/i),
    ).toBeVisible()
    await expect(page.getByText(/may be outdated/i)).toBeVisible()

    // Click Hospital Channeling Page -> plain-English External Redirect Modal appears
    await page
      .getByRole('button', { name: /hospital channeling page/i })
      .first()
      .click()

    const dialog = page.getByRole('dialog', { name: /leaving medibridge ai/i })
    await expect(dialog).toBeVisible()
    const dialogText = await dialog.innerText()
    expect(dialogText).not.toMatch(FORBIDDEN_JARGON)
    expect(dialogText).toMatch(/does not book appointments/i)

    const externalLink = dialog.getByRole('link', {
      name: /continue to hospital website/i,
    })
    await expect(externalLink).toHaveAttribute('target', '_blank')

    await dialog
      .getByRole('button', { name: /stay on medibridge ai/i })
      .click()
    await expect(dialog).toBeHidden()
  })

  test('Catalog Administrator can create, edit, SLMC-verify, and PDPA-suppress a doctor with catalog revisions recorded', async ({
    browser,
  }) => {
    const uniqueSuffix = Date.now()
    const doctorName = `Dr. E2E Catalog ${uniqueSuffix}`
    const updatedTitle = 'Senior Consultant Dermatologist'

    const context = await browser.newContext({
      extraHTTPHeaders: {
        'X-Test-Clerk-User-Id': 'e2e_catalog_admin',
      },
    })

    try {
      const page = await context.newPage()
      await page.goto('/admin/catalog', { waitUntil: 'domcontentloaded' })

      // Accept consent gate if prompted for admin user
      const gate = page.getByRole('region', { name: /before you begin/i })
      if (await gate.isVisible().catch(() => false)) {
        const checkboxes = gate.getByRole('checkbox')
        await checkboxes.nth(0).check()
        await checkboxes.nth(1).check()
        await gate
          .getByRole('button', { name: /i understand and continue/i })
          .click()
        await expect(gate).toBeHidden()
      }

      await expect(
        page.getByRole('heading', { name: 'Catalog Administration', level: 1 }),
      ).toBeVisible()

      const createReason = `E2E test doctor creation ${uniqueSuffix}`
      const updateReason = `E2E title update ${uniqueSuffix}`
      const suppressReason = `E2E PDPA opt-out request ${uniqueSuffix}`

      // 1. Create doctor
      await page.getByRole('button', { name: /add doctor/i }).click()
      await page.getByLabel(/full name/i).fill(doctorName)
      await page.getByLabel(/primary specialty/i).selectOption('dermatology')
      await page.getByLabel(/reason for change/i).fill(createReason)
      await page.getByRole('button', { name: /create doctor/i }).click()

      const doctorCard = page
        .getByTestId('admin-doctor-row')
        .filter({ hasText: doctorName })
      await expect(doctorCard).toBeVisible()

      // 2. Edit doctor
      await doctorCard.getByRole('button', { name: /^edit$/i }).click()
      await page.getByLabel(/role or title/i).fill(updatedTitle)
      await page.getByLabel(/reason for change/i).fill(updateReason)
      await page.getByRole('button', { name: /save changes/i }).click()

      await expect(doctorCard.getByText(updatedTitle)).toBeVisible()

      // 3. Verify SLMC registration
      await doctorCard.getByRole('button', { name: /verify slmc/i }).click()
      await page
        .getByLabel(/slmc registration number/i)
        .fill(`SLMC-E2E-${uniqueSuffix}`)
      await page.getByLabel(/slmc register type/i).selectOption('specialist')
      await page.getByRole('button', { name: /confirm verification/i }).click()

      await expect(
        doctorCard.getByText('Verified Specialist (SLMC)'),
      ).toBeVisible()

      // 4. PDPA opt-out suppression (scrubs PII and replaces canonicalName with tombstone label)
      await doctorCard.getByRole('button', { name: /opt-out removal/i }).click()
      await page.getByLabel(/reason for removal/i).fill(suppressReason)
      const suppressResponsePromise = page.waitForResponse(
        (res) =>
          res.url().includes('/suppress-opt-out') &&
          res.request().method() === 'POST',
      )
      await page
        .getByRole('button', { name: /confirm opt-out removal/i })
        .click()
      const suppressResponse = await suppressResponsePromise
      expect(suppressResponse.ok()).toBe(true)
      const suppressedDoctor = (await suppressResponse.json()) as {
        canonicalName: string
      }

      await expect(doctorCard).toHaveCount(0)
      const suppressedCard = page
        .getByTestId('admin-doctor-row')
        .filter({ hasText: suppressedDoctor.canonicalName })
      await expect(suppressedCard.getByText('Opt-Out Removed')).toBeVisible()

      // 5. Verify catalog_revisions recorded in Change History tab
      await page.getByRole('tab', { name: /change history/i }).click()
      await expect(page.getByText(suppressReason)).toBeVisible()
      await expect(page.getByText(updateReason)).toBeVisible()
    } finally {
      await context.close()
    }
  })
})
