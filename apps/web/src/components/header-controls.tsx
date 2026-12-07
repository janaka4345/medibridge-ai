import { UserButton } from '@clerk/react'
import { Link } from '@tanstack/react-router'
import { LogOut, Stethoscope } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useIdentity } from '@/features/auth/auth-provider'
import type { Role } from '@/features/auth/types'

export function formatRoleLabel(role: Role | null | undefined): string {
  switch (role) {
    case 'catalog_administrator':
      return 'Catalog Administrator'
    case 'clinical_reviewer':
      return 'Clinical Reviewer'
    case 'platform_operator':
      return 'Platform Operator'
    case 'patient':
      return 'Patient'
    default:
      return 'Signed in'
  }
}

export function BrandLogo() {
  return (
    <Link
      to="/"
      className="flex items-center gap-2.5 text-sm font-semibold tracking-tight text-foreground"
    >
      <span className="flex size-8 items-center justify-center rounded-lg bg-primary/10 text-primary">
        <Stethoscope className="size-4" aria-hidden="true" />
      </span>
      <span>MediBridge AI</span>
    </Link>
  )
}

export function HeaderAuthControls({
  signUpVariant = 'default',
}: {
  signUpVariant?: 'default' | 'outline'
}) {
  const {
    me,
    isAuthenticated,
    authMode,
    openSignIn,
    openSignUp,
    signOut,
  } = useIdentity()

  if (isAuthenticated) {
    return (
      <>
        <Badge variant="secondary" data-testid="user-role-badge">
          {formatRoleLabel(me?.role)}
        </Badge>
        {authMode === 'clerk' ? (
          <UserButton />
        ) : (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => {
              void signOut()
            }}
          >
            <LogOut className="mr-1.5 size-3.5" aria-hidden="true" />
            Sign Out
          </Button>
        )}
      </>
    )
  }

  return (
    <>
      <Button type="button" variant="ghost" size="sm" onClick={openSignIn}>
        Sign In
      </Button>
      <Button
        type="button"
        variant={signUpVariant}
        size="sm"
        onClick={openSignUp}
      >
        Sign Up
      </Button>
    </>
  )
}
