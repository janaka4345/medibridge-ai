import { AlertCircle, ExternalLink, ShieldAlert } from 'lucide-react'

import { isSafeExternalUrl } from './formatters'
import type { ExternalRedirectTarget } from './types'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'

interface ExternalRedirectModalProps {
  target: ExternalRedirectTarget | null
  onClose: () => void
}

export function ExternalRedirectModal({
  target,
  onClose,
}: ExternalRedirectModalProps) {
  const safeUrl =
    target && isSafeExternalUrl(target.destinationUrl)
      ? target.destinationUrl
      : null

  return (
    <Dialog
      open={target !== null}
      onOpenChange={(open) => {
        if (!open) {
          onClose()
        }
      }}
    >
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <div className="flex items-center gap-2.5">
            <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300">
              <ShieldAlert className="size-4" aria-hidden="true" />
            </span>
            <div>
              <DialogTitle>Leaving MediBridge AI</DialogTitle>
              <DialogDescription>
                You are opening an external hospital website.
              </DialogDescription>
            </div>
          </div>
        </DialogHeader>

        {target ? (
          <div className="space-y-4 text-sm">
            <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-3.5 text-amber-950 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-100">
              <p className="font-medium">
                MediBridge AI does not book appointments or guarantee live
                consultation slots.
              </p>
              <p className="mt-1.5 text-xs leading-relaxed text-amber-900/90 dark:text-amber-200/90">
                Clinic times and consultation fees shown here are published
                schedules from hospital listings and may have changed. Please
                confirm current availability directly with the hospital before
                visiting.
              </p>
            </div>

            <dl className="grid gap-2 rounded-xl border border-border bg-muted/40 p-3.5 text-xs">
              <div className="flex items-baseline justify-between gap-4">
                <dt className="text-muted-foreground">Doctor</dt>
                <dd className="font-medium text-foreground">
                  {target.doctorName}
                </dd>
              </div>
              <div className="flex items-baseline justify-between gap-4">
                <dt className="text-muted-foreground">Hospital</dt>
                <dd className="font-medium text-foreground">
                  {target.hospitalName}
                </dd>
              </div>
              <div className="flex items-baseline justify-between gap-4">
                <dt className="text-muted-foreground">Destination</dt>
                <dd className="max-w-[260px] truncate font-mono text-[11px] text-muted-foreground">
                  {safeUrl ?? 'Unavailable'}
                </dd>
              </div>
            </dl>

            {!safeUrl ? (
              <div className="flex items-center gap-2 rounded-lg border border-destructive/30 bg-destructive/5 p-3 text-xs text-destructive">
                <AlertCircle className="size-4 shrink-0" aria-hidden="true" />
                <span>
                  A valid external hospital website address is not available for
                  this listing. Please contact the hospital directly by phone.
                </span>
              </div>
            ) : null}
          </div>
        ) : null}

        <DialogFooter className="gap-2 sm:justify-between">
          <Button type="button" variant="outline" onClick={onClose}>
            Stay on MediBridge AI
          </Button>
          {safeUrl ? (
            <Button asChild onClick={onClose}>
              <a href={safeUrl} target="_blank" rel="noopener noreferrer">
                Continue to Hospital Website
                <ExternalLink className="ml-1.5 size-3.5" aria-hidden="true" />
              </a>
            </Button>
          ) : null}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
