export interface TrustPillar {
  title: string
  detail: string
}

export interface HowItWorksStep {
  step: number
  title: string
  description: string
}

export interface FaqItem {
  id: string
  question: string
  answer: string
}

export const TRUST_PILLARS: TrustPillar[] = [
  {
    title: 'SLMC-verified profiles',
    detail:
      'Every Verified Profile records Sri Lanka Medical Council registration status and distinguishes general from specialist registration.',
  },
  {
    title: 'Clinician-reviewed mappings',
    detail:
      'Qualified Sri Lankan Clinical Reviewers approve symptom-to-specialty mappings and deterministic red-flag Safety Gate rules.',
  },
  {
    title: 'Source-attributed schedules',
    detail:
      'Published Schedules display the hospital source and last-checked timestamp without claiming unverified appointment availability.',
  },
  {
    title: 'Non-diagnostic safety',
    detail:
      'Guidance helps Patients navigate to relevant specialties with uncertainty notes, a general physician fallback, and 1990 emergency routing.',
  },
]

export const HOW_IT_WORKS_STEPS: HowItWorksStep[] = [
  {
    step: 1,
    title: 'Describe your concern in plain English',
    description:
      'Share what you are experiencing, how long it has lasted, and your preferred district in Sri Lanka—no clinical jargon required.',
  },
  {
    step: 2,
    title: 'Review Specialty Navigation and red-flag guardrails',
    description:
      'A deterministic Safety Gate checks for urgent symptoms first. For routine concerns, Specialty Navigation suggests relevant specialties with uncertainty notes and a general physician fallback.',
  },
  {
    step: 3,
    title: 'Compare Verified Profiles and Published Schedules',
    description:
      'Browse matching doctors with SLMC verification details and Published Schedules showing hospital source and freshness metadata, then continue to the hospital site to book.',
  },
]

export const FAQ_ITEMS: FaqItem[] = [
  {
    id: 'slmc-verification',
    question: 'How are doctor profiles verified with the SLMC?',
    answer:
      'Each Verified Profile is checked against Sri Lanka Medical Council registration records using an approved verification method and timestamped. MediBridge AI explicitly distinguishes general medical registration from specialist registration so Patients can see a doctor’s verified scope.',
  },
  {
    id: 'schedule-freshness',
    question: 'Why does MediBridge AI show Published Schedules instead of booking directly?',
    answer:
      'A Published Schedule reflects channeling days, times, and hospitals observed from an approved Data Source together with its last-checked timestamp. Because hospital channeling rosters can change between updates, MediBridge AI never guarantees appointment availability and hands you off to the hospital’s official website to confirm and book.',
  },
  {
    id: 'data-privacy',
    question: 'How is my health context handled and stored?',
    answer:
      'Health details you share during Doctor Discovery are used only to generate Specialty Navigation suggestions and match Verified Profiles. Unauthenticated visitors use a temporary Guest Session that expires and is automatically purged after 24 hours; signed-in Patients can choose to keep or delete their Saved History at any time.',
  },
  {
    id: 'non-diagnostic-scope',
    question: 'Does MediBridge AI provide a medical assessment or replace a doctor?',
    answer:
      'No. MediBridge AI is strictly non-diagnostic and provides Specialty Navigation guidance only. It always includes a general physician fallback when symptoms are uncertain. If you or someone nearby has a medical emergency, do not use Doctor Discovery—call 1990 (Suwa Seriya) or go to the nearest Emergency Treatment Unit immediately.',
  },
]
