import { createFileRoute } from '@tanstack/react-router'

import { LandingPage } from '@/features/landing/landing-page'

export const Route = createFileRoute('/')({
  component: HomePage,
})

export function HomePage() {
  return <LandingPage />
}
