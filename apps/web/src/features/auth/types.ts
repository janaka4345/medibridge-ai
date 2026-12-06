import { z } from 'zod'

export const roleSchema = z.enum([
  'patient',
  'catalog_administrator',
  'clinical_reviewer',
  'platform_operator',
])

export type Role = z.infer<typeof roleSchema>

export const consentStatusSchema = z.object({
  activeVersion: z.string(),
  acceptedVersion: z.string().nullable(),
  isAccepted: z.boolean(),
  acceptedAt: z.string().nullable(),
})

export type ConsentStatus = z.infer<typeof consentStatusSchema>

export const meResponseSchema = z.object({
  kind: z.enum(['user', 'guest', 'anonymous']),
  userId: z.string().nullable().optional(),
  clerkUserId: z.string().nullable().optional(),
  role: roleSchema.nullable().optional(),
  roles: z.array(roleSchema).default([]),
  isActive: z.boolean().nullable().optional(),
  guestSessionId: z.string().nullable().optional(),
  guestExpiresAt: z.string().nullable().optional(),
  hasTransferableGuestSession: z.boolean().optional(),
  consent: consentStatusSchema,
})

export type MeResponse = z.infer<typeof meResponseSchema>

export const guestSessionResponseSchema = z.object({
  guestSessionId: z.string(),
  expiresAt: z.string(),
})

export type GuestSessionResponse = z.infer<typeof guestSessionResponseSchema>

export const IDENTITY_ME_QUERY_KEY = ['identity', 'me'] as const
