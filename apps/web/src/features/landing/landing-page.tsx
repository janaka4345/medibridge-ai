import { UserButton } from '@clerk/react'
import { Link } from '@tanstack/react-router'
import {
  ArrowRight,
  CalendarClock,
  ChevronDown,
  LogOut,
  PhoneCall,
  Search,
  ShieldCheck,
  Stethoscope,
} from 'lucide-react'
import { useState } from 'react'

import {
  FAQ_ITEMS,
  HOW_IT_WORKS_STEPS,
  TRUST_PILLARS,
} from './landing-data'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Separator } from '@/components/ui/separator'
import { useIdentity } from '@/features/auth/auth-provider'
import type { Role } from '@/features/auth/types'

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

function MarketingHeader() {
  const {
    me,
    isAuthenticated,
    authMode,
    openSignIn,
    openSignUp,
    signOut,
  } = useIdentity()

  return (
    <header className="sticky top-0 z-30 border-b border-border/80 bg-background/95 backdrop-blur">
      <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-3.5">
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
            aria-label="Landing sections"
            className="flex flex-wrap items-center gap-5 text-sm text-muted-foreground"
          >
            <a
              href="#how-it-works"
              className="transition-colors hover:text-foreground"
            >
              How it works
            </a>
            <a
              href="#trust-safety"
              className="transition-colors hover:text-foreground"
            >
              Trust &amp; Safety
            </a>
            <a href="#faq" className="transition-colors hover:text-foreground">
              FAQ
            </a>
            <Link
              to="/directory"
              className="transition-colors hover:text-foreground"
            >
              Browse Directory
            </Link>
          </nav>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {isAuthenticated ? (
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
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={openSignUp}
              >
                Sign Up
              </Button>
            </>
          )}

          <Button asChild size="sm">
            <Link to="/discover">
              Start Doctor Discovery
              <ArrowRight className="ml-1.5 size-3.5" aria-hidden="true" />
            </Link>
          </Button>
        </div>
      </div>
    </header>
  )
}

function IllustrativePreviewCard() {
  return (
    <Card className="border-border/90 bg-card shadow-sm">
      <CardHeader className="border-b border-border/70 pb-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Badge variant="outline" className="font-normal text-muted-foreground">
            Illustrative example — not a live catalog record
          </Badge>
          <span className="text-xs text-muted-foreground tabular-nums">
            Sample output
          </span>
        </div>
        <CardTitle className="pt-2 text-base font-semibold">
          Specialty Navigation preview
        </CardTitle>
        <CardDescription>
          Non-diagnostic specialty suggestion with uncertainty context and a
          general physician fallback.
        </CardDescription>
      </CardHeader>

      <CardContent className="space-y-4 pt-4">
        <div className="rounded-lg border border-border/80 bg-muted/40 p-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-sm font-medium text-foreground">
              Suggested specialty: Cardiology
            </span>
            <Badge variant="secondary">Moderate match · Non-diagnostic</Badge>
          </div>
          <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">
            Symptoms such as intermittent palpitations can have multiple causes.
            If you are unsure where to start, consult a General Physician
            first.
          </p>
        </div>

        <div className="rounded-lg border border-border/80 bg-background p-3.5">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <p className="text-sm font-semibold text-foreground">
                Dr. Sample Perera
              </p>
              <p className="text-xs text-muted-foreground">
                Consultant Cardiologist · Colombo District
              </p>
            </div>
            <Badge className="gap-1 bg-primary/10 text-primary hover:bg-primary/15">
              <ShieldCheck className="size-3" aria-hidden="true" />
              Verified Profile (SLMC Specialist)
            </Badge>
          </div>

          <Separator className="my-3" />

          <div className="space-y-1.5 text-xs">
            <div className="flex items-center justify-between gap-2 text-foreground">
              <span className="font-medium">Published Schedule</span>
              <span className="text-muted-foreground tabular-nums">
                Tue &amp; Thu · 16:30 – 19:00
              </span>
            </div>
            <div className="flex items-center gap-1.5 text-muted-foreground">
              <CalendarClock className="size-3.5 shrink-0" aria-hidden="true" />
              <span>
                Sample Hospital Colombo · Source: Hospital roster · Checked 2
                hours ago
              </span>
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}

function FaqSection() {
  const [openId, setOpenId] = useState<string | null>(null)

  return (
    <section
      id="faq"
      aria-labelledby="faq-heading"
      className="border-t border-border/80 bg-muted/25 py-16 sm:py-20"
    >
      <div className="mx-auto w-full max-w-4xl px-6">
        <div className="max-w-2xl space-y-2">
          <h2
            id="faq-heading"
            className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl"
          >
            Frequently asked questions
          </h2>
          <p className="text-sm leading-relaxed text-muted-foreground sm:text-base">
            Clear answers on SLMC verification, Published Schedule freshness,
            data privacy, and our non-diagnostic scope.
          </p>
        </div>

        <div className="mt-8 divide-y divide-border rounded-xl border border-border bg-card">
          {FAQ_ITEMS.map((item) => {
            const isOpen = openId === item.id
            const panelId = `faq-panel-${item.id}`
            const buttonId = `faq-button-${item.id}`

            return (
              <div key={item.id} className="px-5 py-4">
                <h3>
                  <button
                    id={buttonId}
                    type="button"
                    aria-expanded={isOpen}
                    aria-controls={panelId}
                    onClick={() => setOpenId(isOpen ? null : item.id)}
                    className="flex w-full items-center justify-between gap-4 text-left text-sm font-medium text-foreground transition-colors hover:text-primary sm:text-base"
                  >
                    <span>{item.question}</span>
                    <ChevronDown
                      className={`size-4 shrink-0 text-muted-foreground transition-transform ${
                        isOpen ? 'rotate-180' : ''
                      }`}
                      aria-hidden="true"
                    />
                  </button>
                </h3>
                <div
                  id={panelId}
                  role="region"
                  aria-labelledby={buttonId}
                  hidden={!isOpen}
                  className="pt-3 text-sm leading-relaxed text-muted-foreground"
                >
                  {item.answer}
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </section>
  )
}

export function LandingPage() {
  return (
    <div className="flex min-h-dvh flex-col bg-background text-foreground">
      <MarketingHeader />

      <main className="flex-1">
        {/* Section 1: Hero */}
        <section className="mx-auto w-full max-w-6xl px-6 py-14 sm:py-20">
          <div className="grid items-start gap-10 lg:grid-cols-12 lg:gap-12">
            <div className="space-y-6 lg:col-span-7">
              <h1 className="max-w-2xl text-3xl font-semibold tracking-tight text-foreground sm:text-5xl sm:leading-[1.12]">
                Find the right specialist and channeling schedule in Sri Lanka
              </h1>

              <p className="max-w-xl text-base leading-relaxed text-muted-foreground sm:text-lg">
                MediBridge AI helps Patients move from a plain-English health
                concern to transparent Specialty Navigation, SLMC-verified
                doctor profiles, and source-attributed Published Schedules.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <Button asChild size="lg">
                  <Link to="/discover">
                    Start Doctor Discovery
                    <ArrowRight className="ml-2 size-4" aria-hidden="true" />
                  </Link>
                </Button>

                <Button asChild variant="outline" size="lg">
                  <Link to="/directory">
                    <Search className="mr-2 size-4" aria-hidden="true" />
                    Browse Directory
                  </Link>
                </Button>
              </div>

              <p className="max-w-xl text-xs leading-relaxed text-muted-foreground">
                Non-diagnostic guidance only: MediBridge AI does not replace a
                qualified doctor and does not guarantee appointment availability.
              </p>
            </div>

            <div className="lg:col-span-5">
              <IllustrativePreviewCard />
            </div>
          </div>
        </section>

        {/* Section 2: Trust & Provenance Strip */}
        <section
          aria-label="Trust and provenance"
          className="border-y border-border/80 bg-muted/35"
        >
          <div className="mx-auto grid w-full max-w-6xl divide-y divide-border/80 px-6 sm:grid-cols-2 sm:divide-y-0 lg:grid-cols-4 lg:divide-x">
            {TRUST_PILLARS.map((pillar) => (
              <div key={pillar.title} className="py-6 sm:px-5 first:sm:pl-0 last:lg:pr-0">
                <h2 className="text-sm font-semibold text-foreground">
                  {pillar.title}
                </h2>
                <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">
                  {pillar.detail}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* Section 3: How It Works */}
        <section
          id="how-it-works"
          aria-labelledby="how-it-works-heading"
          className="mx-auto w-full max-w-6xl px-6 py-16 sm:py-20"
        >
          <div className="max-w-2xl space-y-2">
            <h2
              id="how-it-works-heading"
              className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl"
            >
              How it works
            </h2>
            <p className="text-sm leading-relaxed text-muted-foreground sm:text-base">
              Three transparent steps from describing your concern to comparing
              Verified Profiles and Published Schedules.
            </p>
          </div>

          <ol className="mt-10 grid gap-8 md:grid-cols-3">
            {HOW_IT_WORKS_STEPS.map((item) => (
              <li
                key={item.step}
                className="flex flex-col gap-3 border-t border-border pt-5"
              >
                <span className="inline-flex size-7 items-center justify-center rounded-md bg-primary/10 text-xs font-semibold text-primary tabular-nums">
                  {item.step}
                </span>
                <h3 className="text-base font-semibold text-foreground">
                  {item.title}
                </h3>
                <p className="text-sm leading-relaxed text-muted-foreground">
                  {item.description}
                </p>
              </li>
            ))}
          </ol>
        </section>

        {/* Section 4: Core Capabilities */}
        <section
          aria-labelledby="capabilities-heading"
          className="border-t border-border/80 bg-muted/25 py-16 sm:py-20"
        >
          <div className="mx-auto w-full max-w-6xl px-6">
            <div className="max-w-2xl space-y-2">
              <h2
                id="capabilities-heading"
                className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl"
              >
                Built for clarity and clinical accountability
              </h2>
              <p className="text-sm leading-relaxed text-muted-foreground sm:text-base">
                Every suggestion, profile, and schedule entry shows where it
                came from and how recently it was checked.
              </p>
            </div>

            <div className="mt-10 grid gap-6 lg:grid-cols-12">
              <Card className="lg:col-span-6">
                <CardHeader>
                  <CardTitle className="text-lg">
                    Specialty Navigation with uncertainty &amp; fallback
                  </CardTitle>
                  <CardDescription>
                    Non-diagnostic specialty suggestions grounded in
                    clinician-reviewed mappings.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3 text-sm leading-relaxed text-muted-foreground">
                  <p>
                    Instead of presenting a single opaque answer, Specialty
                    Navigation explains why a specialty may fit, shows
                    uncertainty when symptoms overlap, and always includes a
                    general physician fallback so you have a safe starting
                    point.
                  </p>
                </CardContent>
              </Card>

              <Card className="lg:col-span-3">
                <CardHeader>
                  <CardTitle className="text-lg">Verified Profiles</CardTitle>
                  <CardDescription>
                    Checked SLMC registration with timestamped provenance.
                  </CardDescription>
                </CardHeader>
                <CardContent className="text-sm leading-relaxed text-muted-foreground">
                  Doctor profiles distinguish Sri Lanka Medical Council general
                  registration from specialist registration so Patients can
                  verify credentials before visiting.
                </CardContent>
              </Card>

              <Card className="lg:col-span-3">
                <CardHeader>
                  <CardTitle className="text-lg">Published Schedules</CardTitle>
                  <CardDescription>
                    Hospital channeling times with source and freshness.
                  </CardDescription>
                </CardHeader>
                <CardContent className="text-sm leading-relaxed text-muted-foreground">
                  Every Published Schedule names its approved hospital source
                  and last-checked timestamp, and never makes false promises
                  about appointment availability.
                </CardContent>
              </Card>
            </div>
          </div>
        </section>

        {/* Section 5: Clinical Governance & Safety */}
        <section
          id="trust-safety"
          aria-labelledby="trust-safety-heading"
          className="mx-auto w-full max-w-6xl px-6 py-16 sm:py-20"
        >
          <div className="grid gap-8 lg:grid-cols-12 lg:items-start">
            <div className="space-y-4 lg:col-span-7">
              <h2
                id="trust-safety-heading"
                className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl"
              >
                Clinical governance &amp; safety
              </h2>
              <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground sm:text-base">
                Qualified Sri Lankan Clinical Reviewers author, review, and
                approve the symptom-to-specialty mappings and deterministic
                red-flag Safety Gate rules used across Doctor Discovery.
              </p>
              <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
                Before any conversational guidance runs, the deterministic
                Safety Gate screens for urgent red-flag patterns and fails
                closed to emergency care instructions rather than continuing
                routine specialist search.
              </p>
            </div>

            <aside
              aria-label="Emergency care notice"
              className="rounded-xl border border-amber-500/40 bg-amber-50/70 p-6 text-amber-950 lg:col-span-5 dark:bg-amber-950/30 dark:text-amber-100"
            >
              <div className="flex items-start gap-3">
                <PhoneCall
                  className="mt-0.5 size-5 shrink-0 text-amber-700 dark:text-amber-300"
                  aria-hidden="true"
                />
                <div className="space-y-2.5">
                  <h3 className="text-base font-semibold">
                    In an emergency, call 1990 (Suwa Seriya)
                  </h3>
                  <p className="text-sm leading-relaxed">
                    Do not use Doctor Discovery for severe chest pain, breathing
                    difficulty, sudden weakness, heavy bleeding, or any
                    life-threatening emergency.
                  </p>
                  <Button
                    asChild
                    variant="outline"
                    size="sm"
                    className="border-amber-700/40 bg-background text-foreground hover:bg-amber-100 dark:hover:bg-amber-900/40"
                  >
                    <a href="tel:1990">
                      Call 1990 (Suwa Seriya) or visit the nearest ETU
                    </a>
                  </Button>
                </div>
              </div>
            </aside>
          </div>
        </section>

        {/* Section 6: FAQ */}
        <FaqSection />

        {/* Section 7: Final CTA Band */}
        <section
          aria-label="Get started"
          className="border-t border-border/80 bg-background py-14 sm:py-16"
        >
          <div className="mx-auto flex w-full max-w-6xl flex-col items-start justify-between gap-6 px-6 sm:flex-row sm:items-center">
            <div className="max-w-xl space-y-1.5">
              <h2 className="text-2xl font-semibold tracking-tight text-foreground">
                Ready to find a specialist?
              </h2>
              <p className="text-sm text-muted-foreground">
                Start guided Doctor Discovery or search Verified Profiles and
                Published Schedules directly in the directory.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <Button asChild size="lg">
                <Link to="/discover">
                  Start Doctor Discovery
                  <ArrowRight className="ml-2 size-4" aria-hidden="true" />
                </Link>
              </Button>
              <Button asChild variant="outline" size="lg">
                <Link to="/directory">Browse Directory</Link>
              </Button>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-border bg-muted/30">
        <div className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-6 py-10">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <span className="text-sm font-semibold text-foreground">
              MediBridge AI
            </span>
            <nav
              aria-label="Footer"
              className="flex flex-wrap items-center gap-5 text-sm text-muted-foreground"
            >
              <Link to="/discover" className="hover:text-foreground">
                Doctor Discovery
              </Link>
              <Link to="/directory" className="hover:text-foreground">
                Directory
              </Link>
              <Link to="/history" className="hover:text-foreground">
                Saved History
              </Link>
            </nav>
          </div>

          <p className="max-w-4xl text-xs leading-relaxed text-muted-foreground">
            Clinical and provenance disclaimer: MediBridge AI provides
            non-diagnostic Specialty Navigation and catalog discovery for Sri
            Lanka. It does not provide medical care or replace consultation with
            a qualified medical practitioner. Published Schedules carry source
            and freshness metadata from approved hospital sources and do not
            guarantee appointment availability. For emergencies, call 1990
            (Suwa Seriya) or go to the nearest Emergency Treatment Unit.
          </p>
        </div>
      </footer>
    </div>
  )
}
