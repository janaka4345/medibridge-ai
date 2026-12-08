import { expect, test } from '@playwright/test'

test.describe('MediBridge AI Public Landing Page (/landing-page)', () => {
  test('renders all 7 sections without ConsentGate, toggles FAQ, and navigates to / and /directory', async ({
    page,
  }) => {
    const consoleErrors: string[] = []
    const pageErrors: string[] = []

    page.on('console', (msg) => {
      if (msg.type() === 'error') {
        consoleErrors.push(msg.text())
      }
    })
    page.on('pageerror', (err) => {
      pageErrors.push(err.message)
    })

    await page.goto('/landing-page', { waitUntil: 'domcontentloaded' })

    // 1. Hero & marketing header (no AppShell primary nav, no ConsentGate modal)
    await expect(
      page.getByRole('heading', { level: 1 }),
    ).toBeVisible()
    await expect(
      page.getByRole('navigation', { name: 'Primary' }),
    ).toHaveCount(0)
    await expect(
      page.getByRole('dialog', { name: /consent|disclaimer/i }),
    ).toHaveCount(0)

    await expect(
      page.getByText(/non-diagnostic guidance only/i),
    ).toBeVisible()
    await expect(
      page.getByText(/Illustrative Example — Not a live record/i),
    ).toBeVisible()

    // 2. Trust & Provenance Strip
    await expect(
      page.getByRole('heading', { name: 'SLMC-Verified Profiles' }),
    ).toBeVisible()
    await expect(
      page.getByRole('heading', { name: 'Clinician-Reviewed Mappings' }),
    ).toBeVisible()
    await expect(
      page.getByRole('heading', { name: 'Source-Attributed Schedules' }),
    ).toBeVisible()
    await expect(
      page.getByRole('heading', { name: 'Non-Diagnostic Safety' }),
    ).toBeVisible()

    // 3. How It Works
    await expect(
      page.getByRole('heading', { name: 'How It Works' }),
    ).toBeVisible()

    // 4. Core Capabilities
    await expect(
      page.getByRole('heading', { name: 'Core Capabilities' }),
    ).toBeVisible()

    // 5. Clinical Governance & Safety + 1990 notice
    await expect(
      page.getByRole('heading', { name: 'Clinical Governance & Safety' }),
    ).toBeVisible()
    await expect(
      page.getByText(/Call 1990 \(Suwa Seriya\)/i).first(),
    ).toBeVisible()

    // 6. FAQ accordion interaction
    await expect(
      page.getByRole('heading', { name: 'Frequently Asked Questions' }),
    ).toBeVisible()
    const faqButton = page.getByRole('button', {
      name: /does medibridge ai provide a medical diagnosis/i,
    })
    await expect(faqButton).toHaveAttribute('aria-expanded', 'false')
    await faqButton.click()
    await expect(faqButton).toHaveAttribute('aria-expanded', 'true')

    // 7. Footer links
    const footer = page.getByRole('contentinfo')
    await expect(
      footer.getByRole('link', { name: 'Saved History' }),
    ).toHaveAttribute('href', '/history')

    // Navigate to /directory
    await page.getByRole('link', { name: /browse directory/i }).first().click()
    await expect(page).toHaveURL(/\/directory/)

    // Navigate back to /landing-page and then to /
    await page.goto('/landing-page', { waitUntil: 'domcontentloaded' })
    await page
      .getByRole('link', { name: /start doctor discovery/i })
      .first()
      .click()
    await expect(page).toHaveURL(/\/$/)

    expect(consoleErrors, 'Expected zero console errors').toEqual([])
    expect(pageErrors, 'Expected zero uncaught page errors').toEqual([])
  })
})
