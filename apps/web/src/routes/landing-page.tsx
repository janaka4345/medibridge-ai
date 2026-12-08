import { createFileRoute } from '@tanstack/react-router'

import { LandingPage } from '@/features/landing/landing-page'

export const Route = createFileRoute('/landing-page')({
  component: LandingPageRoute,
})

export function LandingPageRoute() {
  return <LandingPage />
}
