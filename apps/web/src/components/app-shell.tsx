import { UserButton } from '@clerk/react'
import { Link } from '@tanstack/react-router'
import {
  ClipboardCheck,
  History,
  Inbox,
  LogOut,
  Search,
  Shield,
  Stethoscope,
} from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useIdentity } from '@/features/auth/auth-provider'
import type { Role } from '@/features/auth/types'
import { ConsentGate } from '@/features/consent/consent-gate'

const NAV_LINK_CLASS =
  'inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium text-muted-foreground transition-colors hover:bg-muted hover:text-foreground [&.active]:bg-muted [&.active]:text-foreground'

function formatRoleLabel(role: Role | null | undefined): string {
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

export function AppShell({ children }: { children: React.ReactNode }) {
  const {
    me,
    isAuthenticated,
    isClerkSignedIn,
    authMode,
    hasRole,
    canAccessSavedHistory,
    openSignIn,
    openSignUp,
    signOut,
  } = useIdentity()

  const showCatalogAdmin = hasRole('catalog_administrator')
  const showClinicalReview = hasRole('clinical_reviewer')

  return (
    <div className="flex min-h-dvh flex-col bg-background text-foreground">
      <header className="sticky top-0 z-30 border-b border-border/80 bg-background/95 backdrop-blur">
        <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-3">
          <div className="flex flex-wrap items-center gap-6">
            <Link
              to="/"
              className="flex items-center gap-2.5 text-sm font-semibold tracking-tight text-foreground"
            >
              <span className="flex size-8 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <Stethoscope className="size-4" aria-hidden="true" />
              </span>
              <span>MediBridge AI</span>
            </Link>

            <nav
              aria-label="Primary"
              className="flex flex-wrap items-center gap-1"
            >
              <Link to="/" className={NAV_LINK_CLASS}>
                <Stethoscope className="size-3.5" aria-hidden="true" />
                Doctor Discovery
              </Link>

              <Link to="/directory" className={NAV_LINK_CLASS}>
                <Search className="size-3.5" aria-hidden="true" />
                Directory
              </Link>

              {canAccessSavedHistory ? (
                <Link to="/history" className={NAV_LINK_CLASS}>
                  <History className="size-3.5" aria-hidden="true" />
                  Saved History
                </Link>
              ) : null}

              {showCatalogAdmin ? (
                <>
                  <Link to="/admin/catalog" className={NAV_LINK_CLASS}>
                    <Shield className="size-3.5" aria-hidden="true" />
                    Catalog Admin
                  </Link>
                  <Link to="/admin/ingestion" className={NAV_LINK_CLASS}>
                    <Inbox className="size-3.5" aria-hidden="true" />
                    Review Queue
                  </Link>
                </>
              ) : null}

              {showClinicalReview ? (
                <Link to="/clinical/review" className={NAV_LINK_CLASS}>
                  <ClipboardCheck className="size-3.5" aria-hidden="true" />
                  Clinical Review
                </Link>
              ) : null}
            </nav>
          </div>

          <div className="flex items-center gap-2">
            {isAuthenticated || isClerkSignedIn ? (
              <>
                {isAuthenticated ? (
                  <Badge variant="secondary" data-testid="user-role-badge">
                    {formatRoleLabel(me?.role)}
                  </Badge>
                ) : null}
                {authMode === 'clerk' ? (
                  <>
                    <UserButton />
                    {!isAuthenticated ? (
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={() => {
                          void signOut()
                        }}
                      >
                        <LogOut
                          className="mr-1.5 size-3.5"
                          aria-hidden="true"
                        />
                        Sign Out
                      </Button>
                    ) : null}
                  </>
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
            ) : (
              <>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={openSignIn}
                >
                  Sign In
                </Button>
                <Button type="button" size="sm" onClick={openSignUp}>
                  Sign Up
                </Button>
              </>
            )}
          </div>
        </div>
      </header>

      <ConsentGate />

      <div className="flex flex-1 flex-col">{children}</div>
    </div>
  )
}
