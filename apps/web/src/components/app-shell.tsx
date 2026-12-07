import { Link } from '@tanstack/react-router'
import {
  ClipboardCheck,
  History,
  Inbox,
  Search,
  Shield,
  Stethoscope,
} from 'lucide-react'

import { BrandLogo, HeaderAuthControls } from '@/components/header-controls'
import { useIdentity } from '@/features/auth/auth-provider'
import { ConsentGate } from '@/features/consent/consent-gate'

const NAV_LINK_CLASS =
  'inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium text-muted-foreground transition-colors hover:bg-muted hover:text-foreground [&.active]:bg-muted [&.active]:text-foreground'

export function AppShell({ children }: { children: React.ReactNode }) {
  const { hasRole, canAccessSavedHistory } = useIdentity()

  const showCatalogAdmin = hasRole('catalog_administrator')
  const showClinicalReview = hasRole('clinical_reviewer')

  return (
    <div className="flex min-h-dvh flex-col bg-background text-foreground">
      <header className="sticky top-0 z-30 border-b border-border/80 bg-background/95 backdrop-blur">
        <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-3">
          <div className="flex flex-wrap items-center gap-6">
            <BrandLogo />

            <nav
              aria-label="Primary"
              className="flex flex-wrap items-center gap-1"
            >
              <Link to="/discover" className={NAV_LINK_CLASS}>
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
            <HeaderAuthControls />
          </div>
        </div>
      </header>

      <ConsentGate />

      <div className="flex flex-1 flex-col">{children}</div>
    </div>
  )
}
