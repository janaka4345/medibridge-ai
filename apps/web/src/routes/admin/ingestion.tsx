import { createFileRoute } from '@tanstack/react-router'

import { AdminIngestionWorkbench } from '@/features/admin-ingestion/admin-ingestion-workbench'

export const Route = createFileRoute('/admin/ingestion')({
  component: AdminIngestionWorkbench,
})
