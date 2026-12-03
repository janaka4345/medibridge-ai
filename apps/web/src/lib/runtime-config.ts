import { useQuery } from '@tanstack/react-query'
import { z } from 'zod'

export const runtimeConfigSchema = z.object({
  appEnv: z.string(),
  clerkPublishableKey: z.string(),
  features: z.object({
    discovery: z.boolean(),
    manualDirectory: z.boolean(),
    devAllowDraft: z.boolean(),
  }),
})

export type RuntimeConfig = z.infer<typeof runtimeConfigSchema>

export async function fetchRuntimeConfig(): Promise<RuntimeConfig> {
  const response = await fetch('/api/config', {
    headers: { Accept: 'application/json' },
  })
  if (!response.ok) {
    throw new Error(`Unable to load application settings (${response.status})`)
  }
  const data: unknown = await response.json()
  return runtimeConfigSchema.parse(data)
}

export function useRuntimeConfig() {
  return useQuery({
    queryKey: ['runtime-config'],
    queryFn: fetchRuntimeConfig,
    staleTime: 5 * 60 * 1000,
    retry: 1,
  })
}
