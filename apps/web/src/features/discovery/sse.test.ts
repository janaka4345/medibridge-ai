import { describe, expect, it, vi } from 'vitest'

import { consumeDiscoveryStream, parseDiscoverySseFrame } from './sse'

function makeSseResponse(chunks: Array<string>): Response {
  const encoder = new TextEncoder()
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) {
        controller.enqueue(encoder.encode(chunk))
      }
      controller.close()
    },
  })
  return new Response(stream, {
    status: 200,
    headers: {
      'Content-Type': 'text/event-stream',
      'x-vercel-ai-ui-message-stream': 'v1',
    },
  })
}

describe('parseDiscoverySseFrame', () => {
  it('parses [DONE] sentinel', () => {
    expect(parseDiscoverySseFrame('[DONE]')).toEqual({ type: 'done' })
  })

  it('validates all 6 custom data-* payloads and text deltas', () => {
    const status = parseDiscoverySseFrame(
      JSON.stringify({
        type: 'data-status',
        transient: true,
        data: {
          stage: 'checking_safety',
          label: 'Checking for urgent safety signs',
        },
      }),
    )
    expect(status?.type).toBe('data-status')

    const safety = parseDiscoverySseFrame(
      JSON.stringify({
        type: 'data-safety',
        id: 'safety-1',
        data: {
          outcome: 'emergency',
          ruleset_version: '0.1.0-dev',
          watermark_unreviewed: false,
          unreviewed_notice: null,
          escalation_copy: 'Call 1990 immediately.',
          hotline: '1990',
          allow_continue: false,
          matched_rule_ids: ['rf_chest_pain'],
          fail_closed: false,
        },
      }),
    )
    expect(safety).toMatchObject({
      type: 'data-safety',
      data: { outcome: 'emergency', hotline: '1990' },
    })

    const intake = parseDiscoverySseFrame(
      JSON.stringify({
        type: 'data-intake',
        id: 'intake-1',
        data: {
          intake: {
            age_band: 'adult_18_to_64',
            severity: 'mild',
            onset: 'gradual',
            duration_hours: 72,
            is_pregnant: 'unknown',
            symptoms: ['skin_rash'],
            district: 'Colombo',
            city: null,
            day_of_week: null,
            verified_only: false,
          },
          editable: true,
          clarification_turns_used: 0,
        },
      }),
    )
    expect(intake).toMatchObject({
      type: 'data-intake',
      data: { intake: { symptoms: ['skin_rash'], district: 'Colombo' } },
    })

    const specialties = parseDiscoverySseFrame(
      JSON.stringify({
        type: 'data-specialties',
        id: 'spec-1',
        data: {
          items: [
            {
              specialty_code: 'dermatology',
              specialty_id: '11111111-1111-1111-1111-111111111111',
              display_name: 'Dermatology',
              weight: 'primary',
              matched_mapping_ids: ['map_rash'],
              boosted_by_demographics: false,
              is_fallback: false,
            },
            {
              specialty_code: 'general_medicine',
              specialty_id: '22222222-2222-2222-2222-222222222222',
              display_name: 'General Medicine',
              weight: 'secondary',
              matched_mapping_ids: [],
              boosted_by_demographics: false,
              is_fallback: true,
            },
          ],
          fallback_included: true,
          uncertainty_note:
            'These are non-diagnostic suggestions based on what you shared.',
        },
      }),
    )
    expect(specialties?.type).toBe('data-specialties')

    const shortlist = parseDiscoverySseFrame(
      JSON.stringify({
        type: 'data-shortlist',
        id: 'shortlist-1',
        data: {
          doctors: [
            {
              doctor_id: '33333333-3333-3333-3333-333333333333',
              canonical_name: 'Dr. Nimali Perera',
              title: 'Consultant Dermatologist',
              qualifications_text: 'MBBS, MD (Dermatology)',
              verification_status: 'specialist_verified',
              verification_badge_label: 'Verified Specialist (SLMC)',
              specialty_codes: ['dermatology'],
              nearest_distance_km: 4.2,
              affiliations: [
                {
                  hospital_id: '44444444-4444-4444-4444-444444444444',
                  hospital_name: 'Asiri Central Hospital',
                  branch_name: 'Colombo 10',
                  city: 'Colombo',
                  district: 'Colombo',
                  distance_km: 4.2,
                  booking_url: 'https://asirihealth.com/channeling',
                  source_label: 'Asiri Health',
                  schedules: [
                    {
                      schedule_id: '55555555-5555-5555-5555-555555555555',
                      day_of_week: 2,
                      start_time: '16:30:00',
                      end_time: '18:30:00',
                      fee_min_lkr: 3500,
                      fee_max_lkr: 4000,
                      booking_url: 'https://asirihealth.com/channeling',
                      source_url: 'https://asirihealth.com/doctors',
                      last_observed_at: '2026-12-01T08:00:00Z',
                      freshness: 'fresh',
                      is_stale: false,
                    },
                  ],
                  schedule_notice: null,
                },
              ],
            },
          ],
          total: 1,
          applied_radius_km: 15,
          used_district_fallback: false,
        },
      }),
    )
    expect(shortlist?.type).toBe('data-shortlist')

    const degraded = parseDiscoverySseFrame(
      JSON.stringify({
        type: 'data-degraded',
        id: 'deg-1',
        data: {
          reason: 'model_unavailable',
          message: 'Conversational assistant is temporarily unavailable.',
          manual_search_available: true,
          suggested_specialty_codes: ['dermatology'],
          suggested_district: 'Colombo',
        },
      }),
    )
    expect(degraded).toMatchObject({
      type: 'data-degraded',
      data: { suggested_district: 'Colombo' },
    })
  })

  it('returns null safely for invalid JSON or malformed data payloads', () => {
    expect(parseDiscoverySseFrame('{not-json')).toBeNull()
    expect(
      parseDiscoverySseFrame(
        JSON.stringify({
          type: 'data-safety',
          data: { outcome: 'not_a_valid_outcome' },
        }),
      ),
    ).toBeNull()
  })
})

describe('consumeDiscoveryStream', () => {
  it('reassembles frames split across network chunks and dispatches handlers in order', async () => {
    const frame1 = `data: ${JSON.stringify({ type: 'data-status', transient: true, data: { stage: 'checking_safety', label: 'Checking safety' } })}\n\n`
    const frame2 = `data: ${JSON.stringify({ type: 'text-start', id: 't1' })}\n\n`
    const frame3 = `data: ${JSON.stringify({ type: 'text-delta', id: 't1', delta: 'Relevant specialties ' })}\n\n`
    const frame4 = `data: ${JSON.stringify({ type: 'text-delta', id: 't1', delta: 'include Dermatology.' })}\n\n`
    const frame5 = `data: ${JSON.stringify({ type: 'text-end', id: 't1' })}\n\n`
    const frame6 = `data: [DONE]\n\n`

    // Split arbitrarily mid-JSON to test line/frame buffering
    const combined = frame1 + frame2 + frame3 + frame4 + frame5 + frame6
    const response = makeSseResponse([
      combined.slice(0, 35),
      combined.slice(35, 140),
      combined.slice(140),
    ])

    const onStatus = vi.fn()
    const deltas: Array<string> = []
    const onDone = vi.fn()

    await consumeDiscoveryStream(response, {
      onStatus,
      onTextDelta: (delta) => deltas.push(delta),
      onDone,
    })

    expect(onStatus).toHaveBeenCalledWith({
      stage: 'checking_safety',
      label: 'Checking safety',
    })
    expect(deltas.join('')).toBe('Relevant specialties include Dermatology.')
    expect(onDone).toHaveBeenCalledTimes(1)
  })
})
