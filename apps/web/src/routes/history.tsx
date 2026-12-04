import { createFileRoute } from '@tanstack/react-router'
import { History } from 'lucide-react'

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { RoleGuard } from '@/features/auth/role-guard'

export const Route = createFileRoute('/history')({
  component: SavedHistoryPage,
})

function SavedHistoryPage() {
  return (
    <RoleGuard
      requireSignedIn
      requirePatientContent
      sectionTitle="Saved History"
    >
      <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-6 px-6 py-10">
        <header className="space-y-1">
          <h1 className="text-2xl font-semibold tracking-tight">
            Saved History
          </h1>
          <p className="text-sm text-muted-foreground">
            Review or delete your saved doctor discovery conversations at any
            time.
          </p>
        </header>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <History className="size-4" aria-hidden="true" />
              Your Saved Conversations
            </CardTitle>
            <CardDescription>
              Conversations you save while signed in will appear here.
            </CardDescription>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            You have no saved conversations yet.
          </CardContent>
        </Card>
      </main>
    </RoleGuard>
  )
}
