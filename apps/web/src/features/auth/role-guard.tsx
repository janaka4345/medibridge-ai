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
      <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col justify-center px-6 py-12">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-3">
              <div className="flex size-9 items-center justify-center rounded-lg bg-muted text-muted-foreground">
                <Lock className="size-4" aria-hidden="true" />
              </div>
              <div>
                <CardTitle>Sign in required</CardTitle>
                <CardDescription>
                  Sign in to view {sectionTitle}.
                </CardDescription>
              </div>
            </div>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            Guest visits are temporary and do not keep a permanent history.
            Create an account or sign in to save and revisit past searches.
          </CardContent>
          <CardFooter className="flex flex-wrap gap-3">
            <Button type="button" onClick={openSignIn}>
              Sign In
            </Button>
            <Button asChild variant="outline">
              <Link to="/">Back to Doctor Discovery</Link>
            </Button>
          </CardFooter>
        </Card>
      </main>
    )
  }

  const blockedByPatientIsolation =
    requirePatientContent && !canAccessPatientContent
  const blockedByRole =
    allowedRoles !== undefined && !allowedRoles.some((role) => hasRole(role))

  if (blockedByPatientIsolation || blockedByRole) {
    return (
      <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col justify-center px-6 py-12">
        <Card className="border-destructive/30">
          <CardHeader>
            <div className="flex items-center gap-3">
              <div className="flex size-9 items-center justify-center rounded-lg bg-destructive/10 text-destructive">
                <Lock className="size-4" aria-hidden="true" />
              </div>
              <div>
                <CardTitle>Access restricted</CardTitle>
                <CardDescription>
                  Your account does not have permission to open {sectionTitle}.
                </CardDescription>
              </div>
            </div>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            If you believe you should have access to this workspace, please
            contact your MediBridge AI operations administrator.
          </CardContent>
          <CardFooter>
            <Button asChild variant="outline">
              <Link to="/">Return to Doctor Discovery</Link>
            </Button>
          </CardFooter>
        </Card>
      </main>
    )
  }

  return <>{children}</>
}
