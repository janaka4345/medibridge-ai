import { createFileRoute } from '@tanstack/react-router'
import { PhoneCall, Search, Stethoscope } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { useRuntimeConfig } from '@/lib/runtime-config'

export const Route = createFileRoute('/')({
  component: HomePage,
})

function featureStatusLabel(isLoading: boolean, enabled?: boolean): string {
  if (isLoading) {
    return 'Checking...'
  }
  return enabled ? 'Available' : 'Unavailable'
}

export function HomePage() {
  const { data: config, isLoading, isError } = useRuntimeConfig()

  return (
    <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-8 px-6 py-12">
      <header className="flex flex-col gap-3">
        <div className="flex items-center gap-3">
          <div className="flex size-10 items-center justify-center rounded-xl bg-primary/10 text-primary">
            <Stethoscope className="size-5" aria-hidden="true" />
          </div>
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">
              MediBridge AI
            </h1>
            <p className="text-sm text-muted-foreground">
              Sri Lanka specialist discovery and private hospital consultation
              directory
            </p>
          </div>
        </div>
      </header>

      <section
        aria-label="Emergency guidance"
        className="flex items-start gap-3 rounded-xl border border-destructive/30 bg-destructive/5 p-4 text-sm"
      >
        <PhoneCall
          className="mt-0.5 size-4 shrink-0 text-destructive"
          aria-hidden="true"
        />
        <p>
          <strong>Medical emergency?</strong> Call <strong>1990</strong> (Suwa
          Seriya) or go to the nearest Emergency Treatment Unit immediately.
          MediBridge AI helps you find the right specialist and does not provide
          medical diagnoses.
        </p>
      </section>

      <section className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="text-lg">
                Guided Specialist Discovery
              </CardTitle>
              <Badge variant="secondary">
                {featureStatusLabel(isLoading, config?.features.discovery)}
              </Badge>
            </div>
            <CardDescription>
              Describe your symptoms in plain language to see matching medical
              specialties and private hospital consultation options.
            </CardDescription>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            Every suggestion is checked against Sri Lanka clinical safety
            guidance before showing specialists.
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="flex items-center gap-2 text-lg">
                <Search className="size-4" aria-hidden="true" />
                Doctor &amp; Hospital Directory
              </CardTitle>
              <Badge variant="secondary">
                {featureStatusLabel(
                  isLoading,
                  config?.features.manualDirectory,
                )}
              </Badge>
            </div>
            <CardDescription>
              Browse published consultation schedules across private hospitals
              by specialty, hospital, or city.
            </CardDescription>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            {isError
              ? 'Service settings could not be loaded right now. Please refresh in a moment.'
              : 'Schedule details show when each listing was last verified.'}
          </CardContent>
        </Card>
      </section>
    </main>
  )
}
