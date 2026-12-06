import { createFileRoute } from '@tanstack/react-router'

import { DirectoryPage } from '@/features/directory/directory-page'

export interface DirectorySearchParams {
  specialty?: string
  district?: string
  q?: string
}

export const Route = createFileRoute('/directory')({
  validateSearch: (search: Record<string, unknown>): DirectorySearchParams => ({
    specialty:
      typeof search.specialty === 'string' && search.specialty.trim()
        ? search.specialty.trim()
        : undefined,
    district:
      typeof search.district === 'string' && search.district.trim()
        ? search.district.trim()
        : undefined,
    q:
      typeof search.q === 'string' && search.q.trim()
        ? search.q.trim()
        : undefined,
  }),
  component: DirectoryRouteComponent,
})

function DirectoryRouteComponent() {
  const { specialty, district, q } = Route.useSearch()
  return (
    <DirectoryPage
      initialSpecialty={specialty}
      initialDistrict={district}
      initialQuery={q}
    />
  )
}
