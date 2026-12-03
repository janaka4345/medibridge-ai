import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { HomePage } from './index'

describe('HomePage', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('renders MediBridge AI shell with emergency notice and runtime config status', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(
        JSON.stringify({
          appEnv: 'test',
          clerkPublishableKey: 'pk_test_example',
          features: {
            discovery: true,
            manualDirectory: true,
            devAllowDraft: false,
          },
        }),
        {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        },
      ),
    )

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    })

    render(
      <QueryClientProvider client={queryClient}>
        <HomePage />
      </QueryClientProvider>,
    )

    expect(screen.getByRole('heading', { name: /MediBridge AI/i })).toBeTruthy()
    expect(screen.getByText(/1990/i)).toBeTruthy()

    const availableBadges = await screen.findAllByText('Available')
    expect(availableBadges).toHaveLength(2)
  })
})
