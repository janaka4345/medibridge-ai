import { createFileRoute } from '@tanstack/react-router'
import { Shield } from 'lucide-react'

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { RoleGuard } from '@/features/auth/role-guard'

export const Route = createFileRoute('/admin/catalog')({
  component: CatalogAdminPage,
})

function CatalogAdminPage() {
  return (
    <RoleGuard
      allowedRoles={['catalog_administrator']}
      sectionTitle="Catalog Administration"
    >
      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-6 px-6 py-10">
        <header className="space-y-1">
          <h1 className="text-2xl font-semibold tracking-tight">
            Catalog Administration
          </h1>
          <p className="text-sm text-muted-foreground">
            Review pending hospital schedule updates, manage approved hospital
            websites, and maintain doctor profiles.
          </p>
        </header>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <Shield className="size-4" aria-hidden="true" />
              Pending Updates Queue
            </CardTitle>
            <CardDescription>
              Changes collected from approved hospital websites wait here until
              reviewed and published.
            </CardDescription>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            No pending updates are waiting for review right now.
          </CardContent>
        </Card>
      </main>
    </RoleGuard>
  )
}
