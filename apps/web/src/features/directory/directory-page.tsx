import { useQuery } from '@tanstack/react-query'
import {
  AlertTriangle,
  LocateFixed,
  MapPin,
  RotateCcw,
  Search,
  Stethoscope,
  X,
} from 'lucide-react'
import { useState } from 'react'

import { fetchHospitals, fetchSpecialties, searchDoctors } from './api'
import { DoctorCard } from './doctor-card'
import { DoctorProfileDialog } from './doctor-profile-dialog'
import { ExternalRedirectModal } from './external-redirect-modal'
import {
  SRI_LANKA_DISTRICTS,
  getHospitalDisplayName,
  getSpecialtyName,
} from './formatters'
import type {
  DoctorProfile,
  DoctorSearchParams,
  ExternalRedirectTarget,
} from './types'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Spinner } from '@/components/ui/spinner'

const SELECT_CLASS =
  'flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm shadow-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50'

interface GeoCoordinates {
  lat: number
  lng: number
}

export interface DirectoryPageProps {
  initialSpecialty?: string
  initialDistrict?: string
  initialQuery?: string
}

export function DirectoryPage({
  initialSpecialty = '',
  initialDistrict = '',
  initialQuery = '',
}: DirectoryPageProps = {}) {
  const [queryText, setQueryText] = useState(initialQuery)
  const [specialty, setSpecialty] = useState(initialSpecialty)
  const [district, setDistrict] = useState(initialDistrict)
  const [city, setCity] = useState('')
  const [hospitalId, setHospitalId] = useState('')
  const [verifiedOnly, setVerifiedOnly] = useState(false)
  const [location, setLocation] = useState<GeoCoordinates | null>(null)
  const [radiusKm, setRadiusKm] = useState(15)
  const [locationStatus, setLocationStatus] = useState<string | null>(null)
  const [isLocating, setIsLocating] = useState(false)

  const [selectedDoctor, setSelectedDoctor] = useState<DoctorProfile | null>(
    null,
  )
  const [redirectTarget, setRedirectTarget] =
    useState<ExternalRedirectTarget | null>(null)

  const specialtiesQuery = useQuery({
    queryKey: ['catalog', 'specialties'],
    queryFn: fetchSpecialties,
    staleTime: 5 * 60 * 1000,
  })

  const hospitalsQuery = useQuery({
    queryKey: ['catalog', 'hospitals', district],
    queryFn: () => fetchHospitals(district ? { district } : undefined),
    staleTime: 60 * 1000,
  })

  const searchParams: DoctorSearchParams = {
    q: queryText || undefined,
    specialty: specialty || undefined,
    district: district || undefined,
    city: city || undefined,
    hospitalId: hospitalId || undefined,
    verifiedOnly: verifiedOnly || undefined,
    lat: location?.lat,
    lng: location?.lng,
    radiusKm: location ? radiusKm : undefined,
    limit: 30,
  }

  const doctorsQuery = useQuery({
    queryKey: ['catalog', 'doctors', searchParams],
    queryFn: () => searchDoctors(searchParams),
  })

  const hasActiveFilters = Boolean(
    queryText.trim() ||
    specialty ||
    district ||
    city.trim() ||
    hospitalId ||
    verifiedOnly ||
    location,
  )

  function handleResetFilters() {
    setQueryText('')
    setSpecialty('')
    setDistrict('')
    setCity('')
    setHospitalId('')
    setVerifiedOnly(false)
    setLocation(null)
    setRadiusKm(15)
    setLocationStatus(null)
  }

  function handleUseMyLocation() {
    if (typeof navigator === 'undefined' || !('geolocation' in navigator)) {
      setLocationStatus(
        'Location services are not available in this browser. Select a district or city instead.',
      )
      return
    }
    setIsLocating(true)
    setLocationStatus(null)
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setLocation({
          lat: Number(position.coords.latitude.toFixed(5)),
          lng: Number(position.coords.longitude.toFixed(5)),
        })
        setIsLocating(false)
      },
      () => {
        setIsLocating(false)
        setLocationStatus(
          'Could not access your location. You can still filter by district, city, or hospital.',
        )
      },
      { enableHighAccuracy: false, timeout: 8000 },
    )
  }

  const specialties = specialtiesQuery.data ?? []
  const hospitals = hospitalsQuery.data ?? []
  const searchResult = doctorsQuery.data

  return (
    <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-6 px-6 py-8">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-1">
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            Doctor &amp; Hospital Directory
          </h1>
          <p className="text-sm text-muted-foreground">
            Search Sri Lankan doctors, specialties, and published private
            hospital consultation schedules directly.
          </p>
        </div>
        <div className="rounded-lg border border-border bg-muted/40 px-3 py-2 text-xs text-muted-foreground">
          Information guide only · Medical emergencies:{' '}
          <strong className="font-semibold text-destructive">
            1990 Suwa Seriya
          </strong>
        </div>
      </header>

      {/* Filter Bar */}
      <Card>
        <CardContent className="space-y-4 pt-5">
          <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
            <div className="space-y-1.5">
              <label
                htmlFor="directory-search-input"
                className="text-xs font-medium text-muted-foreground"
              >
                Doctor name or qualification
              </label>
              <div className="relative">
                <Search
                  className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-muted-foreground"
                  aria-hidden="true"
                />
                <Input
                  id="directory-search-input"
                  type="search"
                  placeholder="e.g. Dr. Ruwan, MBBS..."
                  value={queryText}
                  onChange={(e) => setQueryText(e.target.value)}
                  className="pl-8"
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="directory-specialty-select"
                className="text-xs font-medium text-muted-foreground"
              >
                Specialty
              </label>
              <select
                id="directory-specialty-select"
                value={specialty}
                onChange={(e) => setSpecialty(e.target.value)}
                className={SELECT_CLASS}
              >
                <option value="">All specialties</option>
                {specialties.map((spec) => (
                  <option key={spec.id} value={spec.code}>
                    {getSpecialtyName(spec)}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="directory-district-select"
                className="text-xs font-medium text-muted-foreground"
              >
                District
              </label>
              <select
                id="directory-district-select"
                value={district}
                onChange={(e) => {
                  setDistrict(e.target.value)
                  setHospitalId('')
                }}
                className={SELECT_CLASS}
              >
                <option value="">All districts</option>
                {SRI_LANKA_DISTRICTS.map((dist) => (
                  <option key={dist} value={dist}>
                    {dist}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="directory-hospital-select"
                className="text-xs font-medium text-muted-foreground"
              >
                Hospital
              </label>
              <select
                id="directory-hospital-select"
                value={hospitalId}
                onChange={(e) => setHospitalId(e.target.value)}
                className={SELECT_CLASS}
              >
                <option value="">All hospitals</option>
                {hospitals.map((hosp) => (
                  <option key={hosp.id} value={hosp.id}>
                    {getHospitalDisplayName(hosp)}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border/60 pt-3">
            <div className="flex flex-wrap items-center gap-3">
              <div className="w-44">
                <label htmlFor="directory-city-input" className="sr-only">
                  City
                </label>
                <Input
                  id="directory-city-input"
                  type="text"
                  placeholder="Filter by city..."
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  className="h-8 text-xs"
                />
              </div>

              <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-foreground">
                <input
                  type="checkbox"
                  checked={verifiedOnly}
                  onChange={(e) => setVerifiedOnly(e.target.checked)}
                  className="size-4 rounded border-input accent-primary"
                />
                Verified profiles only (SLMC)
              </label>

              {location ? (
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="secondary" className="gap-1 text-xs">
                    <MapPin className="size-3" aria-hidden="true" />
                    Near my location
                  </Badge>
                  <label htmlFor="directory-radius-select" className="sr-only">
                    Search radius
                  </label>
                  <select
                    id="directory-radius-select"
                    value={radiusKm}
                    onChange={(e) => setRadiusKm(Number(e.target.value))}
                    className="h-8 rounded-md border border-input bg-background px-2 text-xs"
                  >
                    <option value={5}>Within 5 km</option>
                    <option value={15}>Within 15 km</option>
                    <option value={30}>Within 30 km</option>
                    <option value={50}>Within 50 km</option>
                  </select>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="h-8 px-2 text-xs"
                    onClick={() => setLocation(null)}
                  >
                    <X className="mr-1 size-3" aria-hidden="true" />
                    Clear location
                  </Button>
                </div>
              ) : (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-8 gap-1.5 text-xs"
                  disabled={isLocating}
                  onClick={handleUseMyLocation}
                >
                  <LocateFixed className="size-3.5" aria-hidden="true" />
                  {isLocating ? 'Finding location...' : 'Use my location'}
                </Button>
              )}
            </div>

            {hasActiveFilters ? (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="h-8 gap-1.5 text-xs"
                onClick={handleResetFilters}
              >
                <RotateCcw className="size-3.5" aria-hidden="true" />
                Reset filters
              </Button>
            ) : null}
          </div>

          {locationStatus ? (
            <p className="text-xs text-amber-700 dark:text-amber-300">
              {locationStatus}
            </p>
          ) : null}
        </CardContent>
      </Card>

      {/* Result summary & notices */}
      {searchResult ? (
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
          <p data-testid="directory-result-count">
            Showing{' '}
            <strong className="font-semibold text-foreground">
              {searchResult.items.length}
            </strong>{' '}
            of {searchResult.total} matching{' '}
            {searchResult.total === 1 ? 'doctor' : 'doctors'}
            {searchResult.appliedRadiusKm !== null
              ? ` within ${searchResult.appliedRadiusKm} km`
              : ''}
          </p>
          <p>
            Verified profiles appear first, followed by hospital-sourced
            listings.
          </p>
        </div>
      ) : null}

      {searchResult?.usedDistrictFallback ? (
        <div className="flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50/70 px-4 py-3 text-xs text-amber-950 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-100">
          <AlertTriangle className="size-4 shrink-0" aria-hidden="true" />
          <span>
            Few nearby clinics were found within your selected distance, so
            results were expanded to include the wider district.
          </span>
        </div>
      ) : null}

      {/* Loading / Error / Empty / Results */}
      {doctorsQuery.isLoading ? (
        <div className="flex items-center justify-center gap-2 py-16 text-sm text-muted-foreground">
          <Spinner className="size-4" />
          <span>Searching doctors and published schedules...</span>
        </div>
      ) : doctorsQuery.isError ? (
        <Card className="border-destructive/30">
          <CardContent className="flex flex-col items-start gap-3 py-6 text-sm">
            <p className="font-medium text-destructive">
              We could not load the doctor directory right now.
            </p>
            <p className="text-xs text-muted-foreground">
              Please try again in a moment.
            </p>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void doctorsQuery.refetch()}
            >
              Try again
            </Button>
          </CardContent>
        </Card>
      ) : searchResult && searchResult.items.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center gap-3 py-12 text-center">
            <span className="flex size-10 items-center justify-center rounded-full bg-muted text-muted-foreground">
              <Stethoscope className="size-5" aria-hidden="true" />
            </span>
            <div className="space-y-1">
              <p className="text-sm font-medium text-foreground">
                No matching doctors found
              </p>
              <p className="text-xs text-muted-foreground">
                Try broadening your district, clearing the hospital filter, or
                including hospital-sourced profiles.
              </p>
            </div>
            {hasActiveFilters ? (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handleResetFilters}
              >
                Reset filters
              </Button>
            ) : null}
          </CardContent>
        </Card>
      ) : (
        <section
          aria-label="Doctor directory results"
          className="grid gap-4 lg:grid-cols-2"
        >
          {(searchResult?.items ?? []).map((hit) => (
            <DoctorCard
              key={hit.doctor.id}
              hit={hit}
              onSelectDoctor={(doc) => setSelectedDoctor(doc)}
              onRequestRedirect={(target) => setRedirectTarget(target)}
            />
          ))}
        </section>
      )}

      <DoctorProfileDialog
        doctor={selectedDoctor}
        onClose={() => setSelectedDoctor(null)}
        onRequestRedirect={(target) => {
          setSelectedDoctor(null)
          setRedirectTarget(target)
        }}
      />

      <ExternalRedirectModal
        target={redirectTarget}
        onClose={() => setRedirectTarget(null)}
      />
    </main>
  )
}
