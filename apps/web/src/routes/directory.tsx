import { createFileRoute } from '@tanstack/react-router'
import { Search } from 'lucide-react'

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'

export const Route = createFileRoute('/directory')({
  component: DirectoryPage,
})

function DirectoryPage() {
  return (
    <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-6 px-6 py-10">
      <header className="space-y-1">
        <h1 className="text-2xl font-semibold tracking-tight">
          Doctor &amp; Hospital Directory
        </h1>
        <p className="text-sm text-muted-foreground">
          Browse doctors, specialties, and published private hospital
          consultation schedules across Sri Lanka.
        </p>
      </header>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <Search className="size-4" aria-hidden="true" />
            Directory Search
          </CardTitle>
          <CardDescription>
            Filter doctors by medical specialty, hospital, or city without
            needing to sign in.
          </CardDescription>
        </CardHeader>
        <CardContent className="text-sm text-muted-foreground">
          Published consultation schedules show when each hospital listing was
          last checked.
        </CardContent>
      </Card>
    </main>
  )
}
