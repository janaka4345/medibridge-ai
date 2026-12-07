import { expect, test } from '@playwright/test'

const FORBIDDEN_JARGON =
  /\b(crawler_writer|pg_trgm|JSON|DSL|SQL|TTL|LLM|PII|CRUD|SHA256|pass1_lexical|pass2_structured|dev_allow_draft|approved_by|created_by|unverified_sourced|catalog_revisions|celery|app_user)\b/i

test.describe('Clinical Reviewer Ruleset Governance Workbench', () => {
  test('denies Catalog Administrator and Platform Operator access to /clinical/* and /api/safety/rulesets (403)', async ({
    browser,
  }) => {
    for (const clerkId of ['e2e_catalog_admin', 'e2e_platform_operator']) {
      const context = await browser.newContext({
        extraHTTPHeaders: {
          'X-Test-Clerk-User-Id': clerkId,
        },
      })
      try {
        const page = await context.newPage()

        // Backend API enforces 403 Forbidden
        const apiRes = await context.request.get('/api/safety/rulesets')
        expect(apiRes.status()).toBe(403)

        // Frontend route guard denies access on /clinical/review
        await page.goto('/clinical/review', { waitUntil: 'domcontentloaded' })
        await expect(
          page.getByText('Access restricted', { exact: false }),
        ).toBeVisible()
        await expect(
          page.getByRole('heading', { name: 'Clinical Guidance Governance' }),
        ).toHaveCount(0)
      } finally {
        await context.close()
      }
    }
  })

  test('completes draft -> in_review -> approved -> active across two distinct Clinical Reviewers and rejects self-approval (403)', async ({
    browser,
  }) => {
    const versionNumber = `1.${Math.floor(Date.now() / 1000) % 100000}.0`
    const updatedEmergencyCopy =
      'Medical emergency detected. Call 1990 (Suwa Seriya ambulance) immediately or go straight to the nearest hospital Emergency Treatment Unit (ETU).'

    const reviewer1Context = await browser.newContext({
      extraHTTPHeaders: {
        'X-Test-Clerk-User-Id': 'e2e_clinical_reviewer_1',
      },
    })
    const reviewer2Context = await browser.newContext({
      extraHTTPHeaders: {
        'X-Test-Clerk-User-Id': 'e2e_clinical_reviewer_2',
      },
    })

    let createdRulesetId = ''

    try {
      // --- Reviewer 1: Draft, Compare Diff, Submit for Review, and Verify Self-Approval Rejection ---
      const page1 = await reviewer1Context.newPage()
      await page1.goto('/clinical/review', { waitUntil: 'domcontentloaded' })

      await expect(
        page1.getByRole('heading', {
          name: 'Clinical Guidance Governance',
          level: 1,
        }),
      ).toBeVisible()

      // Verify plain-English UI with zero engineering jargon
      const initialText = await page1.locator('main').innerText()
      expect(initialText).not.toMatch(FORBIDDEN_JARGON)

      // Open New Draft Version editor
      await page1.getByRole('button', { name: /new draft version/i }).click()
      await page1.getByLabel(/version number/i).fill(versionNumber)
      await page1
        .getByLabel(/summary of clinical changes/i)
        .fill('Peer-reviewed Sri Lanka 1990 emergency guidance update')

      // Edit Patient Guidance Copy slot
      await page1
        .getByRole('tab', { name: /patient guidance copy/i })
        .click()
      await page1
        .getByLabel(/emergency guidance \(1990 \/ nearest etu\)/i)
        .fill(updatedEmergencyCopy)

      // Save draft
      const createPromise = page1.waitForResponse(
        (res) =>
          res.url().endsWith('/api/safety/rulesets') &&
          res.request().method() === 'POST',
      )
      await page1.getByRole('button', { name: /save new draft/i }).click()
      const createRes = await createPromise
      expect(createRes.status()).toBe(201)
      const createdBody = (await createRes.json()) as { id: string }
      createdRulesetId = createdBody.id

      // Compare Versions tab opens automatically and highlights the updated guidance
      const diffView = page1.getByTestId('ruleset-diff-view')
      await expect(diffView).toBeVisible()
      await expect(diffView.getByText(updatedEmergencyCopy)).toBeVisible()

      // Submit for review (draft -> in_review)
      const submitPromise = page1.waitForResponse(
        (res) =>
          res.url().includes(`/api/safety/rulesets/${createdRulesetId}/submit`) &&
          res.request().method() === 'POST',
      )
      await page1.getByRole('button', { name: /submit for review/i }).click()
      const submitRes = await submitPromise
      expect(submitRes.ok()).toBe(true)

      // UI blocks self-approval for Reviewer 1
      await expect(
        page1.getByTestId('self-approval-blocked-notice'),
      ).toBeVisible()
      await expect(
        page1.getByRole('button', { name: /approve version/i }),
      ).toBeDisabled()

      // Backend API also strictly rejects self-approval with 403
      const selfApproveRes = await reviewer1Context.request.post(
        `/api/safety/rulesets/${createdRulesetId}/approve`,
        { data: { reason: 'Attempting self-approval' } },
      )
      expect([403, 409]).toContain(selfApproveRes.status())

      // --- Reviewer 2: Approve (in_review -> approved) and Activate (approved -> active) ---
      const page2 = await reviewer2Context.newPage()
      await page2.goto('/clinical/review', { waitUntil: 'domcontentloaded' })

      await expect(
        page2.getByRole('heading', {
          name: 'Clinical Guidance Governance',
          level: 1,
        }),
      ).toBeVisible()

      await page2
        .getByTestId(`ruleset-version-item-${versionNumber}`)
        .click()

      const approveBtn = page2.getByRole('button', {
        name: /approve version/i,
      })
      await expect(approveBtn).toBeEnabled()

      const approvePromise = page2.waitForResponse(
        (res) =>
          res.url().includes(`/api/safety/rulesets/${createdRulesetId}/approve`) &&
          res.request().method() === 'POST',
      )
      await approveBtn.click()
      const approveRes = await approvePromise
      expect(approveRes.ok()).toBe(true)

      const activateBtn = page2.getByRole('button', {
        name: /activate \(make live\)/i,
      })
      await expect(activateBtn).toBeEnabled()

      const activatePromise = page2.waitForResponse(
        (res) =>
          res.url().includes(`/api/safety/rulesets/${createdRulesetId}/activate`) &&
          res.request().method() === 'POST',
      )
      await activateBtn.click()
      const activateRes = await activatePromise
      expect(activateRes.ok()).toBe(true)

      await expect(
        page2.getByRole('status').filter({ hasText: /now live/i }),
      ).toBeVisible()

      // Verify append-only Governance History records full lifecycle
      await page2.getByRole('tab', { name: /governance history/i }).click()
      const auditLog = page2.getByTestId('governance-audit-log')
      await expect(auditLog).toBeVisible()
      await expect(auditLog.getByText('Draft Created')).toBeVisible()
      await expect(auditLog.getByText('Submitted for Review')).toBeVisible()
      await expect(auditLog.getByText('Approved by Reviewer')).toBeVisible()
      await expect(auditLog.getByText('Made Live')).toBeVisible()

      const finalText = await page2.locator('main').innerText()
      expect(finalText).not.toMatch(FORBIDDEN_JARGON)
    } finally {
      await reviewer1Context.close()
      await reviewer2Context.close()
    }
  })
})
