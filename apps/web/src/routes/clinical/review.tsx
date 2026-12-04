import { createFileRoute } from '@tanstack/react-router'
import { ClipboardCheck } from 'lucide-react'

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { RoleGuard } from '@/features/auth/role-guard'

export const Route = createFileRoute('/clinical/review')({
  component: ClinicalReviewPage,
})

function ClinicalReviewPage() {
  return (
    <RoleGuard
      allowedRoles={['clinical_reviewer']}
      sectionTitle="Clinical Review"
    >
      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-6 px-6 py-10">
        <header className="space-y-1">
          <h1 className="text-2xl font-semibold tracking-tight">
            Clinical Review
          </h1>
          <p className="text-sm text-muted-foreground">
            Review emergency guidance rules and symptom-to-specialty mappings
            before they are published to patients.
          </p>
        </header>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <ClipboardCheck className="size-4" aria-hidden="true" />
              Clinical Guidance Review Queue
            </CardTitle>
            <CardDescription>
              Draft clinical guidance updates require approval from a different
              qualified clinical reviewer before publication.
            </CardDescription>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            No draft clinical guidance updates are waiting for review.
          </CardContent>
        </Card>
      </main>
    </RoleGuard>
  )
}
