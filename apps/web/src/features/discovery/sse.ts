import { z } from 'zod'

import {
  degradedCardPayloadSchema,
  intakeCardPayloadSchema,
  safetyCardPayloadSchema,
  shortlistCardPayloadSchema,
  specialtiesCardPayloadSchema,
  statusPayloadSchema,
} from './types'
import type {
  DegradedCardPayload,
  IntakeCardPayload,
  SafetyCardPayload,
  ShortlistCardPayload,
  SpecialtiesCardPayload,
  StatusPayload,
} from './types'

const sseFrameSchema = z.discriminatedUnion('type', [
  z.object({
    type: z.literal('start'),
    messageId: z.string().optional(),
  }),
  z.object({
    type: z.literal('data-status'),
    transient: z.boolean().optional(),
    data: statusPayloadSchema,
  }),
  z.object({
    type: z.literal('data-safety'),
    id: z.string().optional(),
    data: safetyCardPayloadSchema,
  }),
  z.object({
    type: z.literal('data-intake'),
    id: z.string().optional(),
    data: intakeCardPayloadSchema,
  }),
  z.object({
    type: z.literal('data-specialties'),
    id: z.string().optional(),
    data: specialtiesCardPayloadSchema,
  }),
  z.object({
    type: z.literal('data-shortlist'),
    id: z.string().optional(),
    data: shortlistCardPayloadSchema,
  }),
  z.object({
    type: z.literal('data-degraded'),
    id: z.string().optional(),
    data: degradedCardPayloadSchema,
  }),
  z.object({
    type: z.literal('text-start'),
    id: z.string().optional(),
  }),
  z.object({
    type: z.literal('text-delta'),
    id: z.string().optional(),
    delta: z.string(),
  }),
  z.object({
    type: z.literal('text-end'),
    id: z.string().optional(),
  }),
  z.object({
    type: z.literal('finish'),
    finishReason: z.string().optional(),
  }),
])

export type DiscoverySseEvent =
  z.infer<typeof sseFrameSchema> | { type: 'done' }

export interface DiscoveryStreamHandlers {
  onStart?: (messageId?: string) => void
  onStatus?: (payload: StatusPayload) => void
  onSafety?: (payload: SafetyCardPayload) => void
  onIntake?: (payload: IntakeCardPayload) => void
  onSpecialties?: (payload: SpecialtiesCardPayload) => void
  onShortlist?: (payload: ShortlistCardPayload) => void
  onDegraded?: (payload: DegradedCardPayload) => void
  onTextStart?: () => void
  onTextDelta?: (delta: string) => void
  onTextEnd?: () => void
  onDone?: () => void
}

export function parseDiscoverySseFrame(
  rawData: string,
): DiscoverySseEvent | null {
  const trimmed = rawData.trim()
  if (!trimmed) {
    return null
  }
  if (trimmed === '[DONE]') {
    return { type: 'done' }
  }
  let parsedJson: unknown
  try {
    parsedJson = JSON.parse(trimmed)
  } catch {
    return null
  }
  const result = sseFrameSchema.safeParse(parsedJson)
  return result.success ? result.data : null
}

function dispatchEvent(
  event: DiscoverySseEvent,
  handlers: DiscoveryStreamHandlers,
): boolean {
  switch (event.type) {
    case 'start':
      handlers.onStart?.(event.messageId)
      return false
    case 'data-status':
      handlers.onStatus?.(event.data)
      return false
    case 'data-safety':
      handlers.onSafety?.(event.data)
      return false
    case 'data-intake':
      handlers.onIntake?.(event.data)
      return false
    case 'data-specialties':
      handlers.onSpecialties?.(event.data)
      return false
    case 'data-shortlist':
      handlers.onShortlist?.(event.data)
      return false
    case 'data-degraded':
      handlers.onDegraded?.(event.data)
      return false
    case 'text-start':
      handlers.onTextStart?.()
      return false
    case 'text-delta':
      handlers.onTextDelta?.(event.delta)
      return false
    case 'text-end':
      handlers.onTextEnd?.()
      return false
    case 'finish':
      return false
    case 'done':
      handlers.onDone?.()
      return true
  }
}

export async function consumeDiscoveryStream(
  response: Response,
  handlers: DiscoveryStreamHandlers,
): Promise<void> {
  if (!response.body) {
    const text = await response.text()
    let doneCalled = false
    for (const block of text.split(/\r?\n\r?\n/)) {
      const dataLines = block
        .split(/\r?\n/)
        .filter((line) => line.startsWith('data:'))
        .map((line) => line.slice(5).trimStart())
      if (dataLines.length === 0) {
        continue
      }
      const evt = parseDiscoverySseFrame(dataLines.join('\n'))
      if (evt && dispatchEvent(evt, handlers)) {
        doneCalled = true
      }
    }
    if (!doneCalled) {
      handlers.onDone?.()
    }
    return
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let doneCalled = false

  try {
    for (;;) {
      const { value, done } = await reader.read()
      if (done) {
        break
      }
      buffer += decoder.decode(value, { stream: true })
      const blocks = buffer.split(/\r?\n\r?\n/)
      buffer = blocks.pop() ?? ''

      for (const block of blocks) {
        const dataLines = block
          .split(/\r?\n/)
          .filter((line) => line.startsWith('data:'))
          .map((line) => line.slice(5).trimStart())
        if (dataLines.length === 0) {
          continue
        }
        const evt = parseDiscoverySseFrame(dataLines.join('\n'))
        if (evt && dispatchEvent(evt, handlers)) {
          doneCalled = true
        }
      }
    }

    buffer += decoder.decode()
    if (buffer.trim()) {
      const dataLines = buffer
        .split(/\r?\n/)
        .filter((line) => line.startsWith('data:'))
        .map((line) => line.slice(5).trimStart())
      if (dataLines.length > 0) {
        const evt = parseDiscoverySseFrame(dataLines.join('\n'))
        if (evt && dispatchEvent(evt, handlers)) {
          doneCalled = true
        }
      }
    }
  } finally {
    reader.releaseLock()
  }

  if (!doneCalled) {
    handlers.onDone?.()
  }
}
