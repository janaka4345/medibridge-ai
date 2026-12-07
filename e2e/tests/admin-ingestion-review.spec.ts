import { expect, test } from '@playwright/test'

const FORBIDDEN_JARGON =
  /\b(crawler_writer|pg_trgm|JSON|SQL|TTL|LLM|PII|CRUD|unverified_sourced|catalog_revisions|celery|app_user)\b/i

test.describe('Catalog Administrator Ingestion & Staged Review Workbench', () => {
  test('triggers fixture-mode crawl run, maps unmapped specialty in Variant C diff card, approves, and publishes doctor to public directory', async ({
    browser,
  }) => {
    const context = await browser.newContext({
      extraHTTPHeaders: {
        'X-Test-Clerk-User-Id': 'e2e_catalog_admin',
      },
    })

    try {
      const page = await context.newPage()
      await page.goto('/admin/ingestion', { waitUntil: 'domcontentloaded' })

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
        page.getByRole('heading', {
          name: 'Doctor Directory Review',
          level: 1,
        }),
      ).toBeVisible()

      // 1. Open Hospital Websites tab, verify Nawaloka is locked, and trigger Durdans fixture crawl
      await page.getByRole('tab', { name: /hospital websites/i }).click()

      const nawalokaCard = page.getByTestId('data-source-card-nawaloka')
      await expect(nawalokaCard).toBeVisible()
      await expect(
        nawalokaCard.getByText(/waiting for hospital permission/i),
      ).toBeVisible()

      const sourcesText = await page.locator('main, body').first().innerText()
      expect(sourcesText).not.toMatch(FORBIDDEN_JARGON)

      const durdansCard = page.getByTestId('data-source-card-durdans')
      await expect(durdansCard).toBeVisible()

      const triggerResponsePromise = page.waitForResponse(
        (res) =>
          res.url().includes('/api/ingestion/admin/data-sources/') &&
          res.url().includes('/crawl-runs') &&
          res.request().method() === 'POST',
      )
      await durdansCard
        .getByRole('button', { name: /check website for updates/i })
        .click()
      const triggerResponse = await triggerResponsePromise
      expect(triggerResponse.status()).toBe(201)

      // 2. Verify Check History tab shows completed telemetry for Durdans
      await page.getByRole('tab', { name: /check history/i }).click()
      const completedRunCard = page
        .getByTestId('crawl-run-card')
        .filter({ hasText: 'Durdans Hospital Resident Consultants' })
        .filter({ hasText: 'Completed' })
        .first()
      await expect(completedRunCard).toBeVisible({ timeout: 30_000 })

      const historyText = await page.locator('main, body').first().innerText()
      expect(historyText).not.toMatch(FORBIDDEN_JARGON)

      // 3. Switch to Pending Review, filter to Needs specialty match, and review Dr. T. Wickramasinghe
      await page.getByRole('tab', { name: /pending review/i }).click()
      await page
        .getByRole('button', { name: /^needs specialty match \(\d+\)$/i })
        .click()

      const stagedRow = page
        .getByTestId('staged-change-row')
        .filter({ hasText: /wickramasinghe/i })
        .first()
      await expect(stagedRow).toBeVisible({ timeout: 15_000 })

      // Expand if not already auto-expanded
      const toggleBtn = stagedRow.locator('button[aria-expanded]').first()
      if ((await toggleBtn.getAttribute('aria-expanded')) !== 'true') {
        await toggleBtn.click()
      }

      // Verify clean Source Details and zero engineering jargon inside expanded Variant C diff card
      await expect(stagedRow.getByText('Source Details')).toBeVisible()
      const cardText = await stagedRow.innerText()
      expect(cardText).not.toMatch(FORBIDDEN_JARGON)

      // Map unmapped specialty "Interventional Electrophysiology" -> Cardiology
      const aliasSelect = stagedRow.getByLabel(
        /match specialty for interventional electrophysiology/i,
      )
      await expect(aliasSelect).toBeVisible()
      await aliasSelect.selectOption('cardiology')

      // Approve & Publish
      const approveResponsePromise = page.waitForResponse(
        (res) =>
          res.url().includes('/api/ingestion/admin/staged-changes/') &&
          res.url().includes('/approve') &&
          res.request().method() === 'POST',
      )
      await stagedRow
        .getByRole('button', { name: /approve & publish/i })
        .click()
      const approveResponse = await approveResponsePromise
      expect(approveResponse.ok()).toBe(true)

      await expect(
        page.getByRole('status').filter({ hasText: /published/i }),
      ).toBeVisible()

      // 4. Verify the newly published doctor appears in the public directory under Cardiology
      await page.goto('/directory', { waitUntil: 'domcontentloaded' })
      await page.getByLabel(/specialty/i).selectOption('cardiology')
      await expect(page.getByText(/wickramasinghe/i).first()).toBeVisible({
        timeout: 15_000,
      })
    } finally {
      await context.close()
    }
  })
})
