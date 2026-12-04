import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ShieldCheck } from 'lucide-react'
import { useEffect, useId, useState } from 'react'

import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { useIdentity } from '@/features/auth/auth-provider'
import {
  IDENTITY_ME_QUERY_KEY,
  consentStatusSchema,
} from '@/features/auth/types'
import { apiJson, onConsentRequired } from '@/lib/api-client'

interface ConsentAcceptPayload {
  consentVersion: string
  disclaimerAccepted: boolean
  healthContextAccepted: boolean
}

async function submitConsent(payload: ConsentAcceptPayload) {
  const data = await apiJson<unknown>('/api/consent', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  return consentStatusSchema.parse(data)
}

export function ConsentGate() {
  const { me, isLoading, canAccessPatientContent } = useIdentity()
  const queryClient = useQueryClient()
  const [triggeredBy428, setTriggeredBy428] = useState(false)
  const [disclaimerChecked, setDisclaimerChecked] = useState(false)
  const [healthContextChecked, setHealthContextChecked] = useState(false)

  const disclaimerId = useId()
  const healthContextId = useId()

  useEffect(() => {
    return onConsentRequired(() => {
      setTriggeredBy428(true)
    })
  }, [])

  const acceptMutation = useMutation({
    mutationFn: submitConsent,
    onSuccess: async () => {
      setTriggeredBy428(false)
      setDisclaimerChecked(false)
      setHealthContextChecked(false)
      await queryClient.invalidateQueries({ queryKey: IDENTITY_ME_QUERY_KEY })
    },
  })

  if (isLoading || !me || !canAccessPatientContent) {
    return null
  }

  const requiresConsent = !me.consent.isAccepted || triggeredBy428
  if (!requiresConsent) {
    return null
  }

  const canSubmit =
    disclaimerChecked && healthContextChecked && !acceptMutation.isPending

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!canSubmit || !me) {
      return
    }
    acceptMutation.mutate({
      consentVersion: me.consent.activeVersion,
      disclaimerAccepted: true,
      healthContextAccepted: true,
    })
  }

  return (
    <section
      aria-label="Before you begin"
      className="mx-auto w-full max-w-4xl px-6 pt-6"
    >
      <Card className="border-primary/30 bg-card shadow-sm">
        <CardHeader>
          <div className="flex items-start gap-3">
            <div className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
              <ShieldCheck className="size-5" aria-hidden="true" />
            </div>
            <div className="space-y-1">
              <CardTitle className="text-lg">
                Before you begin using MediBridge AI
              </CardTitle>
              <CardDescription>
                Please review and confirm these two notices before describing
                symptoms or exploring guided doctor recommendations.
              </CardDescription>
            </div>
          </div>
        </CardHeader>

        <form onSubmit={handleSubmit}>
          <CardContent className="space-y-4 text-sm">
            {triggeredBy428 ? (
              <div
                role="alert"
                className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-3.5 py-2.5 text-amber-950 dark:text-amber-100"
              >
                Please confirm our updated notice below to continue using guided
                specialist discovery.
              </div>
            ) : null}

            <label
              htmlFor={disclaimerId}
              className="flex cursor-pointer items-start gap-3 rounded-lg border border-border/80 bg-muted/30 p-3.5 transition-colors hover:bg-muted/50"
            >
              <input
                id={disclaimerId}
                type="checkbox"
                checked={disclaimerChecked}
                onChange={(e) => setDisclaimerChecked(e.target.checked)}
                className="mt-0.5 size-4 shrink-0 rounded border-input accent-primary"
              />
              <span>
                <strong className="font-medium text-foreground">
                  Not a medical diagnosis:
                </strong>{' '}
                <span className="text-muted-foreground">
                  MediBridge AI helps you find suitable medical specialties and
                  private hospital consultation schedules in Sri Lanka. It does
                  not diagnose conditions or replace a qualified doctor. For
                  emergencies, contact 1990 Suwa Seriya or visit the nearest
                  Emergency Treatment Unit immediately.
                </span>
              </span>
            </label>

            <label
              htmlFor={healthContextId}
              className="flex cursor-pointer items-start gap-3 rounded-lg border border-border/80 bg-muted/30 p-3.5 transition-colors hover:bg-muted/50"
            >
              <input
                id={healthContextId}
                type="checkbox"
                checked={healthContextChecked}
                onChange={(e) => setHealthContextChecked(e.target.checked)}
                className="mt-0.5 size-4 shrink-0 rounded border-input accent-primary"
              />
              <span>
                <strong className="font-medium text-foreground">
                  How your health details are used:
                </strong>{' '}
                <span className="text-muted-foreground">
                  The symptoms and preferences you share are used only to
                  suggest relevant specialties and matching doctors. Guest
                  visits are temporary and automatically cleared after 24 hours
                  unless you sign in and choose to save them.
                </span>
              </span>
            </label>

            {acceptMutation.isError ? (
              <p role="alert" className="text-sm text-destructive">
                We could not save your confirmation right now. Please try again.
              </p>
            ) : null}
          </CardContent>

          <CardFooter className="flex flex-wrap items-center justify-between gap-3 pt-4">
            <span className="text-xs text-muted-foreground">
              Notice version {me.consent.activeVersion}
            </span>
            <Button type="submit" disabled={!canSubmit}>
              {acceptMutation.isPending
                ? 'Saving confirmation...'
                : 'I understand and continue'}
            </Button>
          </CardFooter>
        </form>
      </Card>
    </section>
  )
}
