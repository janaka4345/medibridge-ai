import { Link } from '@tanstack/react-router'
import { Lock } from 'lucide-react'

import { useIdentity } from './auth-provider'
import type { Role } from './types'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'

interface RoleGuardProps {
  allowedRoles?: Role[]
  requireSignedIn?: boolean
  requirePatientContent?: boolean
  sectionTitle: string
  children: React.ReactNode
}

function GuardNoticeCard({
  title,
  description,
  body,
  tone,
  actions,
}: {
  title: string
  description: string
  body: string
  tone: 'neutral' | 'restricted'
  actions: React.ReactNode
}) {
  const isRestricted = tone === 'restricted'
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col justify-center px-6 py-12">
      <Card className={isRestricted ? 'border-destructive/30' : undefined}>
        <CardHeader>
          <div className="flex items-center gap-3">
            <div
              className={
                isRestricted
                  ? 'flex size-9 items-center justify-center rounded-lg bg-destructive/10 text-destructive'
                  : 'flex size-9 items-center justify-center rounded-lg bg-muted text-muted-foreground'
              }
            >
              <Lock className="size-4" aria-hidden="true" />
            </div>
            <div>
              <CardTitle>{title}</CardTitle>
              <CardDescription>{description}</CardDescription>
            </div>
          </div>
        </CardHeader>
        <CardContent className="text-sm text-muted-foreground">
          {body}
        </CardContent>
        <CardFooter className="flex flex-wrap gap-3">{actions}</CardFooter>
      </Card>
    </main>
  )
}

export function RoleGuard({
  allowedRoles,
  requireSignedIn = false,
  requirePatientContent = false,
  sectionTitle,
  children,
}: RoleGuardProps) {
  const {
    isLoading,
    isAuthenticated,
    hasRole,
    canAccessPatientContent,
    openSignIn,
  } = useIdentity()

  if (isLoading) {
    return (
      <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-6 px-6 py-12">
        <p className="text-sm text-muted-foreground">
          Checking access permissions...
        </p>
      </main>
    )
  }

  if (requireSignedIn && !isAuthenticated) {
    return (
      <GuardNoticeCard
        title="Sign in required"
        description={`Sign in to view ${sectionTitle}.`}
        body="Guest visits are temporary and do not keep a permanent history. Create an account or sign in to save and revisit past searches."
        tone="neutral"
        actions={
          <>
            <Button type="button" onClick={openSignIn}>
              Sign In
            </Button>
            <Button asChild variant="outline">
              <Link to="/discover">Back to Doctor Discovery</Link>
            </Button>
          </>
        }
      />
    )
  }

  const blockedByPatientIsolation =
    requirePatientContent && !canAccessPatientContent
  const blockedByRole =
    allowedRoles !== undefined && !allowedRoles.some((role) => hasRole(role))

  if (blockedByPatientIsolation || blockedByRole) {
    return (
      <GuardNoticeCard
        title="Access restricted"
        description={`Your account does not have permission to open ${sectionTitle}.`}
        body="If you believe you should have access to this workspace, please contact your MediBridge AI platform operations team."
        tone="restricted"
        actions={
          <Button asChild variant="outline">
            <Link to="/discover">Return to Doctor Discovery</Link>
          </Button>
        }
      />
    )
  }

  return <>{children}</>
}
