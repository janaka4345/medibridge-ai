import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ArrowRightLeft, CheckCircle2, X } from 'lucide-react'
import { useState } from 'react'

import { transferGuestSession } from './api'
import { DISCOVERY_THREADS_QUERY_KEY } from './types'
import { Button } from '@/components/ui/button'
import { useIdentity } from '@/features/auth/auth-provider'
import { IDENTITY_ME_QUERY_KEY } from '@/features/auth/types'

export function GuestTransferBanner() {
  const { me, isAuthenticated, canAccessSavedHistory } = useIdentity()
  const queryClient = useQueryClient()
  const [dismissed, setDismissed] = useState(false)
  const [transferredCount, setTransferredCount] = useState<number | null>(null)

  const transferMutation = useMutation({
    mutationFn: transferGuestSession,
    onSuccess: async (result) => {
      setTransferredCount(result.transferredThreadCount)
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: IDENTITY_ME_QUERY_KEY }),
        queryClient.invalidateQueries({
          queryKey: DISCOVERY_THREADS_QUERY_KEY,
        }),
      ])
    },
  })

  if (!isAuthenticated || !canAccessSavedHistory || dismissed) {
    return null
  }

  if (transferredCount !== null) {
    return (
      <div
        role="status"
        className="flex items-center justify-between gap-3 rounded-xl border border-emerald-300 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-950 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-100"
      >
        <div className="flex items-center gap-2">
          <CheckCircle2 className="size-4 shrink-0" aria-hidden="true" />
          <span>
            {transferredCount > 0
              ? `Saved ${transferredCount} guest ${transferredCount === 1 ? 'conversation' : 'conversations'} to your account.`
              : 'Your guest session has been linked to your account.'}
          </span>
        </div>
        <button
          type="button"
          aria-label="Dismiss notice"
          onClick={() => setDismissed(true)}
          className="text-emerald-800 hover:text-emerald-950"
        >
          <X className="size-3.5" aria-hidden="true" />
        </button>
      </div>
    )
  }

  if (!me?.hasTransferableGuestSession) {
    return null
  }

  return (
    <div
      role="region"
      aria-label="Save guest conversation"
      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-primary/30 bg-primary/5 px-4 py-3 text-xs text-foreground"
    >
      <div className="flex items-center gap-2.5">
        <ArrowRightLeft
          className="size-4 shrink-0 text-primary"
          aria-hidden="true"
        />
        <div>
          <p className="font-semibold">
            Save your earlier guest conversation to your account?
          </p>
          <p className="text-muted-foreground">
            Otherwise guest conversations are automatically cleared after 24
            hours.
          </p>
        </div>
      </div>

      <div className="flex items-center gap-2">
        <Button
          type="button"
          size="xs"
          disabled={transferMutation.isPending}
          onClick={() => transferMutation.mutate()}
        >
          {transferMutation.isPending ? 'Saving…' : 'Save to My Account'}
        </Button>
        <Button
          type="button"
          size="xs"
          variant="ghost"
          onClick={() => setDismissed(true)}
        >
          Dismiss
        </Button>
      </div>
    </div>
  )
}
