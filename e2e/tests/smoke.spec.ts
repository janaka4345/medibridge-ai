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
    'runtime config returns valid JSON and health probes match target boundary',
    { tag: '@smoke' },
    async ({ request, baseURL }) => {
      const targetUrl = new URL(baseURL ?? 'http://localhost:3000')
      const isLocalTarget =
        targetUrl.hostname === 'localhost' || targetUrl.hostname === '127.0.0.1'

      if (isLocalTarget) {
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
      } else {
        // On public HTTPS (dev behind Caddy), /healthz and /readyz remain private/internal (ADR-0006)
        const healthzResponse = await request.get('/healthz')
        expect(healthzResponse.status()).toBe(404)
        const readyzResponse = await request.get('/readyz')
        expect(readyzResponse.status()).toBe(404)
      }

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
    'landing page renders on / and discovery workspace renders on /discover with zero console or page errors',
    { tag: '@smoke' },
    async ({ page }) => {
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

      // Do not use 'networkidle': Clerk's bot-protection script
      // (*.client.protect.clerk.com/probe) keeps connections open, so the
      // network never goes idle. Web-first assertions below auto-wait instead.
      await page.goto('/', { waitUntil: 'domcontentloaded' })

      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      await expect(
        page.getByRole('region', { name: /before you begin/i }),
      ).toHaveCount(0)
      await expect(
        page.getByRole('link', { name: /start doctor discovery/i }).first(),
      ).toHaveAttribute('href', '/discover')
      await expect(
        page.getByRole('link', { name: /browse directory/i }).first(),
      ).toHaveAttribute('href', '/directory')

      await page.goto('/discover', { waitUntil: 'domcontentloaded' })

      await expect(
        page.getByRole('heading', { name: 'MediBridge AI', level: 1 }),
      ).toBeVisible()
      await expect(
        page.getByText(/Call 1990 \(Suwa Seriya\)/i),
      ).toBeVisible()
      await expect(
        page.getByRole('heading', { name: 'Your Conversation' }),
      ).toBeVisible()
      await expect(
        page.getByRole('heading', { name: 'Your Health Summary' }),
      ).toBeVisible()

      expect(consoleErrors, 'Expected zero console errors').toEqual([])
      expect(pageErrors, 'Expected zero uncaught page errors').toEqual([])
    },
  )
})
