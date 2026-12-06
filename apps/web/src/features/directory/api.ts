import type {
  DoctorProfile,
  DoctorSearchParams,
  DoctorSearchResponse,
  Hospital,
  Specialty,
} from './types'
import { apiJson } from '@/lib/api-client'

export function buildDoctorSearchUrl(params: DoctorSearchParams): string {
  const search = new URLSearchParams()
  if (params.specialty) {
    search.append('specialty', params.specialty)
  }
  if (params.q?.trim()) {
    search.set('q', params.q.trim())
  }
  if (params.district?.trim()) {
    search.set('district', params.district.trim())
  }
  if (params.city?.trim()) {
    search.set('city', params.city.trim())
  }
  if (params.hospitalId) {
    search.set('hospitalId', params.hospitalId)
  }
  if (params.lat !== undefined && params.lng !== undefined) {
    search.set('lat', String(params.lat))
    search.set('lng', String(params.lng))
    if (params.radiusKm !== undefined) {
      search.set('radiusKm', String(params.radiusKm))
    }
  }
  if (params.verifiedOnly) {
    search.set('verifiedOnly', 'true')
  }
  if (params.limit !== undefined) {
    search.set('limit', String(params.limit))
  }
  if (params.offset !== undefined) {
    search.set('offset', String(params.offset))
  }
  const qs = search.toString()
  return qs ? `/api/catalog/doctors?${qs}` : '/api/catalog/doctors'
}

export async function fetchSpecialties(): Promise<Specialty[]> {
  return apiJson<Specialty[]>('/api/catalog/specialties')
}

export async function fetchHospitals(params?: {
  district?: string
  city?: string
}): Promise<Hospital[]> {
  const search = new URLSearchParams()
  if (params?.district?.trim()) {
    search.set('district', params.district.trim())
  }
  if (params?.city?.trim()) {
    search.set('city', params.city.trim())
  }
  const qs = search.toString()
  return apiJson<Hospital[]>(
    qs ? `/api/catalog/hospitals?${qs}` : '/api/catalog/hospitals',
  )
}

export async function searchDoctors(
  params: DoctorSearchParams,
): Promise<DoctorSearchResponse> {
  return apiJson<DoctorSearchResponse>(buildDoctorSearchUrl(params))
}

export async function fetchDoctorDetail(
  doctorId: string,
): Promise<DoctorProfile> {
  return apiJson<DoctorProfile>(`/api/catalog/doctors/${doctorId}`)
}
