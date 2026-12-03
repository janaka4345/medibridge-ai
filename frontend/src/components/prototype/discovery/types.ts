import type {
  DiscoveryScenario,
  DoctorShortlistItem,
  PublishedScheduleEntry,
  SpecialtySuggestion,
  StructuredIntakeState,
} from '../mock-data'

export interface ChatTurn {
  id: string
  role: 'patient' | 'assistant'
  text: string
  timestamp: string
}

export interface DiscoveryVariantProps {
  scenario: DiscoveryScenario
  consented: boolean
  consentTimestamp: string | null
  isGuest: boolean
  intake: StructuredIntakeState
  messages: ChatTurn[]
  selectedSpecialtyId: string | null
  specialties: SpecialtySuggestion[]
  doctors: DoctorShortlistItem[]
  emergencyReason: string | null
  draftMessage: string
  redirectTarget: {
    doctorName: string
    schedule: PublishedScheduleEntry
  } | null
  onSetScenario: (scenario: DiscoveryScenario) => void
  onAcceptConsent: () => void
  onUpdateIntake: (next: StructuredIntakeState) => void
  onSelectSpecialty: (specialtyId: string | null) => void
  onDraftChange: (text: string) => void
  onSendMessage: () => void
  onTriggerEmergency: (reason: string) => void
  onClarifyNonEmergency: () => void
  onOpenRedirect: (doctorName: string, schedule: PublishedScheduleEntry) => void
  onCloseRedirect: () => void
}
