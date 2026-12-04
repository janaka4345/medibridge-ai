import { Outlet, createFileRoute } from '@tanstack/react-router'

import { RoleGuard } from '@/features/auth/role-guard'

export const Route = createFileRoute('/admin')({
  component: AdminLayout,
})

function AdminLayout() {
  return (
    <RoleGuard
      allowedRoles={['catalog_administrator']}
      sectionTitle="Catalog Administration"
    >
      <Outlet />
    </RoleGuard>
  )
}
