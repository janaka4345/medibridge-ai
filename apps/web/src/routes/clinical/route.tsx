import { Outlet, createFileRoute } from '@tanstack/react-router'

import { RoleGuard } from '@/features/auth/role-guard'

export const Route = createFileRoute('/clinical')({
  component: ClinicalLayout,
})

function ClinicalLayout() {
  return (
    <RoleGuard
      allowedRoles={['clinical_reviewer']}
      sectionTitle="Clinical Review"
    >
      <Outlet />
    </RoleGuard>
  )
}
