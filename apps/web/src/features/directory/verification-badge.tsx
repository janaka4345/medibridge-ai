import { AlertTriangle, Info, ShieldCheck } from 'lucide-react'

import type { SlmcRegisterType, VerificationStatus } from './types'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

interface VerificationBadgeProps {
  status: VerificationStatus
  label: string
  slmcRegisterType?: SlmcRegisterType | null
  className?: string
}

export function VerificationBadge({
  status,
  label,
  slmcRegisterType,
  className,
}: VerificationBadgeProps) {
  if (status === 'specialist_verified') {
    return (
      <Badge
        data-testid="verification-badge"
        data-verification-tier={status}
        className={cn(
          'gap-1 border-emerald-700/20 bg-emerald-700 text-white hover:bg-emerald-700',
          className,
        )}
      >
        <ShieldCheck className="size-3.5" aria-hidden="true" />
        <span>{label}</span>
        {slmcRegisterType === 'specialist' ? (
          <span className="sr-only">Specialist Register</span>
        ) : null}
      </Badge>
    )
  }

  if (status === 'general_verified') {
    return (
      <Badge
        data-testid="verification-badge"
        data-verification-tier={status}
        className={cn(
          'gap-1 border-sky-700/20 bg-sky-700/10 text-sky-900 hover:bg-sky-700/15 dark:bg-sky-950/60 dark:text-sky-200',
          className,
        )}
      >
        <ShieldCheck className="size-3.5" aria-hidden="true" />
        <span>{label}</span>
        {slmcRegisterType === 'general' ? (
          <span className="sr-only">General Register</span>
        ) : null}
      </Badge>
    )
  }

  if (status === 'verification_expired') {
    return (
      <Badge
        data-testid="verification-badge"
        data-verification-tier={status}
        variant="outline"
        className={cn(
          'gap-1 border-amber-400 bg-amber-50 text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200',
          className,
        )}
      >
        <AlertTriangle className="size-3.5" aria-hidden="true" />
        <span>{label}</span>
      </Badge>
    )
  }

  return (
    <Badge
      data-testid="verification-badge"
      data-verification-tier={status}
      variant="outline"
      className={cn(
        'gap-1 border-border bg-muted/60 text-muted-foreground',
        className,
      )}
    >
      <Info className="size-3.5" aria-hidden="true" />
      <span>{label}</span>
    </Badge>
  )
}
