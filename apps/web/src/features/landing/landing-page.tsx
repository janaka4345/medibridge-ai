import { UserButton } from '@clerk/react'
import { Link } from '@tanstack/react-router'
import {
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  Clock,
  Compass,
  FileCheck2,
  LogOut,
  MessageSquareText,
  PhoneCall,
  Search,
  ShieldAlert,
  ShieldCheck,
  Stethoscope,
} from 'lucide-react'

import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from '@/components/ui/accordion'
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

const TRUST_PILLARS = [
  {
    icon: ShieldCheck,
    title: 'SLMC-Verified Profiles',
    description:
      'Distinguishes general registration from specialist registration with verification timestamps.',
  },
  {
    icon: FileCheck2,
    title: 'Clinician-Reviewed Mappings',
    description:
      'Symptom-to-specialty mappings and Clinical Rulesets approved by Sri Lankan Clinical Reviewers.',
  },
  {
    icon: CalendarClock,
    title: 'Source-Attributed Schedules',
    description:
      'Every Published Schedule records its approved hospital source and observation freshness.',
  },
  {
    icon: ShieldAlert,
    title: 'Non-Diagnostic Safety',
    description:
      'Deterministic Safety Gate checks and clear 1990 (Suwa Seriya) emergency escalation.',
  },
] as const

const HOW_IT_WORKS_STEPS = [
  {
    step: '01',
    icon: MessageSquareText,
    title: 'Describe your concern in plain English',
    description:
      'Share what you are experiencing, how long it has lasted, and your location or hospital preferences without needing medical terminology.',
  },
  {
    step: '02',
    icon: ShieldCheck,
    title: 'Review Specialty Navigation and Safety Gate guardrails',
    description:
      'A deterministic Safety Gate checks for urgent red flags first. Clinician-reviewed mappings then present Specialty Navigation options with uncertainty indicators and a general physician fallback.',
  },
  {
    step: '03',
    icon: Search,
    title: 'Compare Verified Profiles and Published Schedules',
    description:
      'Review relevant doctors with Verified Profile badges, SLMC registration tiers, and Published Schedules carrying source and freshness metadata.',
  },
] as const

const CORE_CAPABILITIES = [
  {
    icon: Compass,
    title: 'Specialty Navigation',
    summary:
      'Non-diagnostic guidance to help you identify relevant medical specialties from your reported context.',
    points: [
      'Always displays uncertainty indicators rather than single-answer certainty.',
      'Includes a general physician fallback when symptoms span multiple areas or remain unclear.',
      'Never provides a medical diagnosis or replaces in-person clinical assessment.',
    ],
  },
  {
    icon: ShieldCheck,
    title: 'Verified Profiles',
    summary:
      'Transparent Sri Lanka Medical Council (SLMC) registration checks on every verified doctor listing.',
    points: [
      'Clearly distinguishes general registration from specialist Sri Lanka Medical Council registration.',
      'Records the verification method and timestamp on each Verified Profile.',
      'Shows hospital affiliations and languages spoken to support informed choice.',
    ],
  },
  {
    icon: CalendarClock,
    title: 'Published Schedules',
    summary:
      'Channeling days, times, and hospitals observed from approved public hospital sources.',
    points: [
      'Carries source attribution and last-observed freshness metadata on every entry.',
      'Never guarantees live slot availability or real-time booking confirmation.',
      'Helps Patients prepare before contacting a hospital or channeling center directly.',
    ],
  },
] as const

const FAQ_ITEMS = [
  {
    value: 'non-diagnostic',
    question: 'Does MediBridge AI provide a medical diagnosis?',
    answer:
      'No. MediBridge AI provides non-diagnostic Specialty Navigation to help you identify which medical specialties may be relevant to your concern, always alongside uncertainty indicators and a general physician fallback. It is not a medical diagnosis or clinical consultation.',
  },
  {
    value: 'slmc-verification',
    question: 'How are Verified Profiles checked?',
    answer:
      'A Verified Profile has its identity and Sri Lanka Medical Council (SLMC) registration fields checked through an approved verification method and timestamped, clearly distinguishing general registration from specialist registration.',
  },
  {
    value: 'schedule-freshness',
    question: 'Do Published Schedules guarantee a live bookable slot?',
    answer:
      'No. A Published Schedule is a channeling day, time, and hospital entry observed from an approved source with provenance and freshness metadata. It is never a guarantee of live slot availability—please confirm directly with the hospital or channeling service.',
  },
  {
    value: 'data-privacy',
    question: 'How is my health context handled when I start Doctor Discovery?',
    answer:
      'Before any Doctor Discovery interaction begins, you review and accept a versioned Consent Record explaining non-diagnostic scope and health-context processing. Guest Sessions expire automatically after 24 hours, or you can sign in to keep Saved History.',
  },
  {
    value: 'emergency',
    question: 'What should I do in a medical emergency?',
    answer:
      'Do not use Doctor Discovery or Specialty Navigation during an emergency. Call 1990 (Suwa Seriya) immediately or go to the nearest hospital Emergency Treatment Unit (ETU).',
  },
] as const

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

export function LandingPage() {
  const { me, isAuthenticated, authMode, openSignIn, openSignUp, signOut } =
    useIdentity()

  return (
    <div className="flex min-h-dvh flex-col bg-background text-foreground">
      <header className="sticky top-0 z-30 border-b border-border/80 bg-background/95 backdrop-blur">
        <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-3">
          <div className="flex flex-wrap items-center gap-6">
            <Link
              to="/landing-page"
              className="flex items-center gap-2.5 text-sm font-semibold tracking-tight text-foreground"
            >
              <span className="flex size-8 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <Stethoscope className="size-4" aria-hidden="true" />
              </span>
              <span>MediBridge AI</span>
            </Link>

            <nav
              aria-label="Landing page sections"
              className="hidden items-center gap-1 md:flex"
            >
              <a
                href="#how-it-works"
                className="inline-flex items-center rounded-md px-3 py-1.5 text-sm font-medium text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
              >
                How it works
              </a>
              <a
                href="#trust-safety"
                className="inline-flex items-center rounded-md px-3 py-1.5 text-sm font-medium text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
              >
                Trust &amp; Safety
              </a>
              <a
                href="#faq"
                className="inline-flex items-center rounded-md px-3 py-1.5 text-sm font-medium text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
              >
                FAQ
              </a>
            </nav>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button asChild variant="ghost" size="sm">
              <Link to="/directory">Browse Directory</Link>
            </Button>
            <Button asChild size="sm">
              <Link to="/">Start Doctor Discovery</Link>
            </Button>

            <Separator
              orientation="vertical"
              className="mx-1 hidden h-5 sm:block"
            />

            {isAuthenticated ? (
              <div className="flex items-center gap-2">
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
              </div>
            ) : (
              <div className="flex items-center gap-1.5">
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
              </div>
            )}
          </div>
        </div>
      </header>

      <main className="flex-1">
        {/* 1. Hero */}
        <section className="border-b border-border/70 bg-gradient-to-b from-muted/35 via-background to-background">
          <div className="mx-auto grid w-full max-w-6xl gap-10 px-6 py-16 lg:grid-cols-12 lg:items-center lg:py-20">
            <div className="space-y-6 lg:col-span-7">
              <Badge
                variant="outline"
                className="border-primary/30 bg-primary/5 text-primary"
              >
                Sri Lanka • Clinician-Governed Specialty Navigation
              </Badge>

              <h1 className="text-3xl font-semibold tracking-tight text-foreground sm:text-4xl lg:text-5xl">
                Find the right medical specialty and verified doctors in Sri
                Lanka — transparently.
              </h1>

              <p className="max-w-2xl text-base leading-relaxed text-muted-foreground sm:text-lg">
                Describe your health concern in plain English to explore
                clinician-reviewed{' '}
                <strong className="font-medium text-foreground">
                  Specialty Navigation
                </strong>
                , compare SLMC{' '}
                <strong className="font-medium text-foreground">
                  Verified Profiles
                </strong>
                , and inspect source-attributed{' '}
                <strong className="font-medium text-foreground">
                  Published Schedules
                </strong>
                .
              </p>

              <div className="flex flex-wrap items-center gap-3">
                <Button asChild size="lg">
                  <Link to="/">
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

              <p className="text-xs leading-relaxed text-muted-foreground">
                Non-diagnostic guidance only: MediBridge AI helps you navigate
                specialties and inspect source-attributed schedules, and does
                not guarantee live bookable slots.
              </p>
            </div>

            <div className="lg:col-span-5">
              <Card className="border-border/90 bg-card shadow-sm">
                <CardHeader className="space-y-2 border-b border-border/60 pb-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Badge variant="secondary" className="text-xs">
                      Illustrative Example — Not a live record
                    </Badge>
                    <span className="text-xs text-muted-foreground">
                      Fictional preview
                    </span>
                  </div>
                  <CardTitle className="text-base">
                    Specialty Navigation &amp; Shortlist Preview
                  </CardTitle>
                  <CardDescription>
                    Example of how Patient results pair guidance with
                    provenance.
                  </CardDescription>
                </CardHeader>

                <CardContent className="space-y-4 pt-5">
                  <div className="rounded-lg border border-border/80 bg-muted/40 p-3.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                        Specialty Navigation
                      </span>
                      <Badge variant="outline" className="text-xs">
                        Moderate match
                      </Badge>
                    </div>
                    <p className="mt-1.5 text-sm font-semibold text-foreground">
                      Cardiology • General Physician fallback included
                    </p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      Based on clinician-reviewed mappings. Uncertainty is shown
                      when multiple specialties may apply.
                    </p>
                  </div>

                  <div className="rounded-lg border border-border/80 bg-background p-3.5">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <p className="text-sm font-semibold text-foreground">
                          Dr. Kavinda Perera (Fictional)
                        </p>
                        <p className="text-xs text-muted-foreground">
                          SLMC Reg. SLMC-00000 • Specialist Registration
                        </p>
                      </div>
                      <Badge
                        variant="outline"
                        className="border-primary/30 bg-primary/10 text-primary"
                      >
                        <CheckCircle2
                          className="mr-1 size-3"
                          aria-hidden="true"
                        />
                        Verified Profile
                      </Badge>
                    </div>

                    <Separator className="my-3" />

                    <div className="space-y-1.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-medium text-foreground">
                          Published Schedule
                        </span>
                        <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                          <Clock className="size-3" aria-hidden="true" />
                          Observed 2 hours ago
                        </span>
                      </div>
                      <p className="text-xs text-muted-foreground">
                        Nawaloka Hospital, Colombo • Wed &amp; Fri, 5:00 PM –
                        7:00 PM
                      </p>
                      <p className="text-[11px] text-muted-foreground">
                        Source: Hospital Public Schedule (Illustrative — does
                        not guarantee live slot availability)
                      </p>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </div>
          </div>
        </section>

        {/* 2. Trust & Provenance Strip */}
        <section
          aria-label="Trust and provenance highlights"
          className="border-b border-border/70 bg-muted/30"
        >
          <div className="mx-auto grid w-full max-w-6xl gap-6 px-6 py-8 sm:grid-cols-2 lg:grid-cols-4">
            {TRUST_PILLARS.map((pillar) => {
              const Icon = pillar.icon
              return (
                <div key={pillar.title} className="flex items-start gap-3">
                  <span className="mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-lg border border-border bg-card text-primary">
                    <Icon className="size-4" aria-hidden="true" />
                  </span>
                  <div className="space-y-1">
                    <h2 className="text-sm font-semibold text-foreground">
                      {pillar.title}
                    </h2>
                    <p className="text-xs leading-relaxed text-muted-foreground">
                      {pillar.description}
                    </p>
                  </div>
                </div>
              )
            })}
          </div>
        </section>

        {/* 3. How It Works */}
        <section
          id="how-it-works"
          className="border-b border-border/70 bg-background"
        >
          <div className="mx-auto w-full max-w-6xl px-6 py-16">
            <div className="max-w-2xl space-y-2">
              <p className="text-xs font-semibold uppercase tracking-wider text-primary">
                Three-step journey
              </p>
              <h2 className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
                How It Works
              </h2>
              <p className="text-sm leading-relaxed text-muted-foreground sm:text-base">
                Move from an everyday health concern to a transparent shortlist
                without guesswork or hidden rules.
              </p>
            </div>

            <div className="mt-10 grid gap-6 md:grid-cols-3">
              {HOW_IT_WORKS_STEPS.map((item) => {
                const Icon = item.icon
                return (
                  <Card key={item.step} className="border-border/80 bg-card">
                    <CardHeader className="space-y-3">
                      <div className="flex items-center justify-between">
                        <span className="flex size-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                          <Icon className="size-5" aria-hidden="true" />
                        </span>
                        <span className="font-mono text-xs font-semibold text-muted-foreground">
                          STEP {item.step}
                        </span>
                      </div>
                      <CardTitle className="text-lg">{item.title}</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <p className="text-sm leading-relaxed text-muted-foreground">
                        {item.description}
                      </p>
                    </CardContent>
                  </Card>
                )
              })}
            </div>
          </div>
        </section>

        {/* 4. Core Capabilities */}
        <section className="border-b border-border/70 bg-muted/20">
          <div className="mx-auto w-full max-w-6xl px-6 py-16">
            <div className="max-w-2xl space-y-2">
              <p className="text-xs font-semibold uppercase tracking-wider text-primary">
                Platform pillars
              </p>
              <h2 className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
                Core Capabilities
              </h2>
              <p className="text-sm leading-relaxed text-muted-foreground sm:text-base">
                Every stage of Doctor Discovery is designed around explicit
                uncertainty, verified registration, and schedule provenance.
              </p>
            </div>

            <div className="mt-10 grid gap-6 lg:grid-cols-3">
              {CORE_CAPABILITIES.map((capability) => {
                const Icon = capability.icon
                return (
                  <Card
                    key={capability.title}
                    className="border-border/80 bg-card"
                  >
                    <CardHeader className="space-y-2">
                      <span className="flex size-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                        <Icon className="size-5" aria-hidden="true" />
                      </span>
                      <CardTitle className="text-lg">
                        {capability.title}
                      </CardTitle>
                      <CardDescription>{capability.summary}</CardDescription>
                    </CardHeader>
                    <CardContent>
                      <ul className="space-y-2.5 text-sm text-muted-foreground">
                        {capability.points.map((point) => (
                          <li key={point} className="flex items-start gap-2">
                            <CheckCircle2
                              className="mt-0.5 size-4 shrink-0 text-primary"
                              aria-hidden="true"
                            />
                            <span>{point}</span>
                          </li>
                        ))}
                      </ul>
                    </CardContent>
                  </Card>
                )
              })}
            </div>
          </div>
        </section>

        {/* 5. Clinical Governance & Safety */}
        <section
          id="trust-safety"
          className="border-b border-border/70 bg-background"
        >
          <div className="mx-auto grid w-full max-w-6xl gap-8 px-6 py-16 lg:grid-cols-12 lg:items-start">
            <div className="space-y-4 lg:col-span-7">
              <p className="text-xs font-semibold uppercase tracking-wider text-primary">
                Clinical oversight
              </p>
              <h2 className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
                Clinical Governance &amp; Safety
              </h2>
              <p className="text-sm leading-relaxed text-muted-foreground sm:text-base">
                Qualified Sri Lankan{' '}
                <strong className="font-medium text-foreground">
                  Clinical Reviewers
                </strong>{' '}
                review and approve symptom-to-specialty mappings, escalation
                copy, and deterministic{' '}
                <strong className="font-medium text-foreground">
                  Safety Gate
                </strong>{' '}
                rules inside versioned{' '}
                <strong className="font-medium text-foreground">
                  Clinical Rulesets
                </strong>
                .
              </p>
              <p className="text-sm leading-relaxed text-muted-foreground">
                The{' '}
                <strong className="font-medium text-foreground">
                  Safety Gate
                </strong>{' '}
                runs deterministically without relying on generative AI
                judgment, failing closed to emergency guidance whenever red-flag
                patterns are detected.
              </p>
            </div>

            <div className="lg:col-span-5">
              <Card className="border-destructive/30 bg-destructive/5">
                <CardHeader className="space-y-2">
                  <div className="flex items-center gap-2 text-destructive">
                    <PhoneCall className="size-5" aria-hidden="true" />
                    <CardTitle className="text-base text-foreground">
                      Emergency Care — Call 1990 (Suwa Seriya)
                    </CardTitle>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3 text-sm leading-relaxed text-muted-foreground">
                  <p>
                    If you or someone with you is experiencing chest pain,
                    difficulty breathing, sudden weakness, severe bleeding, or
                    another urgent emergency, do not wait for Doctor Discovery.
                  </p>
                  <p className="font-medium text-foreground">
                    Call 1990 (Suwa Seriya) immediately or go to the nearest
                    Emergency Treatment Unit (ETU).
                  </p>
                </CardContent>
              </Card>
            </div>
          </div>
        </section>

        {/* 6. FAQ */}
        <section id="faq" className="border-b border-border/70 bg-muted/20">
          <div className="mx-auto w-full max-w-4xl px-6 py-16">
            <div className="space-y-2 text-center">
              <p className="text-xs font-semibold uppercase tracking-wider text-primary">
                Common questions
              </p>
              <h2 className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
                Frequently Asked Questions
              </h2>
              <p className="text-sm text-muted-foreground sm:text-base">
                Clear answers on SLMC verification, Published Schedule
                freshness, privacy, and safety boundaries.
              </p>
            </div>

            <Card className="mt-10 border-border/80 bg-card px-6 py-2">
              <Accordion type="single" collapsible className="w-full">
                {FAQ_ITEMS.map((item) => (
                  <AccordionItem key={item.value} value={item.value}>
                    <AccordionTrigger>{item.question}</AccordionTrigger>
                    <AccordionContent className="leading-relaxed text-muted-foreground">
                      {item.answer}
                    </AccordionContent>
                  </AccordionItem>
                ))}
              </Accordion>
            </Card>
          </div>
        </section>

        {/* 7. Final CTA Band */}
        <section className="bg-background">
          <div className="mx-auto w-full max-w-6xl px-6 py-16">
            <Card className="border-border/80 bg-muted/35 p-8 sm:p-10">
              <div className="flex flex-col items-start justify-between gap-6 lg:flex-row lg:items-center">
                <div className="max-w-2xl space-y-2">
                  <h2 className="text-2xl font-semibold tracking-tight text-foreground">
                    Ready to explore relevant specialties and verified doctors?
                  </h2>
                  <p className="text-sm leading-relaxed text-muted-foreground sm:text-base">
                    Begin guided Doctor Discovery with a quick Consent Record
                    acknowledgement, or browse the directory directly.
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-3">
                  <Button asChild size="lg">
                    <Link to="/">
                      Start Doctor Discovery
                      <ArrowRight className="ml-2 size-4" aria-hidden="true" />
                    </Link>
                  </Button>
                  <Button asChild variant="outline" size="lg">
                    <Link to="/directory">Browse Directory</Link>
                  </Button>
                </div>
              </div>
            </Card>
          </div>
        </section>
      </main>

      <footer className="border-t border-border/80 bg-muted/20">
        <div className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-6 py-10">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-foreground">
              <Stethoscope className="size-4 text-primary" aria-hidden="true" />
              <span>MediBridge AI</span>
            </div>

            <nav
              aria-label="Footer navigation"
              className="flex flex-wrap items-center gap-6 text-sm text-muted-foreground"
            >
              <Link to="/" className="transition-colors hover:text-foreground">
                Doctor Discovery
              </Link>
              <Link
                to="/directory"
                className="transition-colors hover:text-foreground"
              >
                Directory
              </Link>
              <Link
                to="/history"
                className="transition-colors hover:text-foreground"
              >
                Saved History
              </Link>
            </nav>
          </div>

          <Separator />

          <p className="text-xs leading-relaxed text-muted-foreground">
            Clinical &amp; Provenance Disclaimer: MediBridge AI provides
            non-diagnostic Specialty Navigation and doctor directory information
            for Sri Lanka. It is not a substitute for professional medical
            advice, clinical assessment, or emergency care. Verified Profiles
            reflect timestamped Sri Lanka Medical Council (SLMC) checks, and
            Published Schedules reflect source-attributed observations rather
            than guarantees of live slot availability. In an emergency, call
            1990 (Suwa Seriya) or visit the nearest ETU.
          </p>
        </div>
      </footer>
    </div>
  )
}
