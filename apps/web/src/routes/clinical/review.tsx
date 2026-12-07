import { createFileRoute } from '@tanstack/react-router'

import { ClinicalGovernanceWorkbench } from '@/features/clinical-governance/clinical-governance-workbench'

export const Route = createFileRoute('/clinical/review')({
  component: ClinicalGovernanceWorkbench,
})
