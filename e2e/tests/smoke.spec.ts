import { expect, test } from '@playwright/test'

interface RuntimeConfigPayload {
  appEnv: string
  clerkPublishableKey: string
  features: {
    discovery: boolean
    manualDirectory: boolean
    devAllowDraft: boolean
  }
}

test.describe('MediBridge AI @smoke', () => {
  test(
    'backend readiness and runtime config endpoints return valid JSON',
    { tag: '@smoke' },
    async ({ request }) => {
      const readyzResponse = await request.get('/readyz')
      expect(readyzResponse.status()).toBe(200)
      const readyzBody = await readyzResponse.json()
      expect(readyzBody).toEqual({
        status: 'ready',
        checks: {
          database: 'ok',
          redis: 'ok',
        },
      })

      const configResponse = await request.get('/api/config')
      expect(configResponse.status()).toBe(200)
      expect(configResponse.headers()['content-type']).toContain(
        'application/json',
      )

      const config = (await configResponse.json()) as RuntimeConfigPayload
      expect(typeof config.appEnv).toBe('string')
      expect(config.appEnv.length).toBeGreaterThan(0)
      expect(typeof config.clerkPublishableKey).toBe('string')
      expect(typeof config.features?.discovery).toBe('boolean')
      expect(typeof config.features?.manualDirectory).toBe('boolean')
      expect(typeof config.features?.devAllowDraft).toBe('boolean')
    },
  )

  test(
    'home page renders MediBridge AI shell with zero console or page errors',
    { tag: '@smoke' },
    async ({ page, request }) => {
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

      const configResponse = await request.get('/api/config')
      expect(configResponse.status()).toBe(200)
      const config = (await configResponse.json()) as RuntimeConfigPayload

      // Do not use 'networkidle': Clerk's bot-protection script
      // (*.client.protect.clerk.com/probe) keeps connections open, so the
      // network never goes idle. Web-first assertions below auto-wait instead.
      await page.goto('/', { waitUntil: 'domcontentloaded' })

      await expect(
        page.getByRole('heading', { name: 'MediBridge AI', level: 1 }),
      ).toBeVisible()
      await expect(
        page.getByText(/Call 1990 \(Suwa Seriya\)/i),
      ).toBeVisible()
      await expect(
        page.getByText('Guided Specialist Discovery'),
      ).toBeVisible()
      await expect(
        page.getByText('Doctor & Hospital Directory'),
      ).toBeVisible()

      const expectedDiscoveryLabel = config.features.discovery
        ? 'Available'
        : 'Unavailable'
      const expectedDirectoryLabel = config.features.manualDirectory
        ? 'Available'
        : 'Unavailable'

      await expect(page.getByText('Checking...')).toHaveCount(0)
      await expect(page.getByText(expectedDiscoveryLabel).first()).toBeVisible()
      await expect(page.getByText(expectedDirectoryLabel).first()).toBeVisible()

      expect(consoleErrors, 'Expected zero console errors').toEqual([])
      expect(pageErrors, 'Expected zero uncaught page errors').toEqual([])
    },
  )
})
