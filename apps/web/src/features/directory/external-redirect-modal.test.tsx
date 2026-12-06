import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { ExternalRedirectModal } from './external-redirect-modal'

const FORBIDDEN_JARGON = /\b(LLM|PII|DB|schema|token|TTL|API)\b/i

describe('ExternalRedirectModal', () => {
  afterEach(() => {
    cleanup()
  })

  it('shows plain-English non-booking notice and external link before navigating to a hospital website', () => {
    const onClose = vi.fn()

    render(
      <ExternalRedirectModal
        target={{
          doctorName: 'Dr. Ruwan Jayawardena',
          hospitalName: 'Durdans Hospital (Colombo 03)',
          destinationUrl: 'https://www.durdans.com/channeling',
        }}
        onClose={onClose}
      />,
    )

    const dialog = screen.getByRole('dialog', {
      name: /leaving medibridge ai/i,
    })
    expect(dialog).toBeTruthy()
    expect(dialog.textContent).not.toMatch(FORBIDDEN_JARGON)
    expect(dialog.textContent).toMatch(/does not book appointments/i)
    expect(dialog.textContent).toMatch(/live/i)
    expect(dialog.textContent).toContain('Dr. Ruwan Jayawardena')
    expect(dialog.textContent).toContain('Durdans Hospital (Colombo 03)')

    const externalLink = screen.getByRole('link', {
      name: /continue to hospital website/i,
    })
    expect(externalLink.getAttribute('href')).toBe(
      'https://www.durdans.com/channeling',
    )
    expect(externalLink.getAttribute('target')).toBe('_blank')
    expect(externalLink.getAttribute('rel')).toContain('noopener')

    fireEvent.click(
      screen.getByRole('button', { name: /stay on medibridge ai/i }),
    )
    expect(onClose).toHaveBeenCalledTimes(1)
  })

  it('does not render an external link when the destination URL is unsafe', () => {
    render(
      <ExternalRedirectModal
        target={{
          doctorName: 'Dr. Test',
          hospitalName: 'Test Hospital',
          destinationUrl: 'javascript:alert(1)',
        }}
        onClose={vi.fn()}
      />,
    )

    expect(
      screen.queryByRole('link', { name: /continue to hospital website/i }),
    ).toBeNull()
    expect(screen.getByText(/website address is not available/i)).toBeTruthy()
  })
})
