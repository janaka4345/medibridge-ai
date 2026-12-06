import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Ban,
  Building2,
  CalendarClock,
  CheckCircle2,
  Edit3,
  History,
  Lock,
  Plus,
  Search,
  ShieldCheck,
  Tag,
  UserRound,
} from 'lucide-react'
import { useState } from 'react'

import {
  createDoctor,
  createHospital,
  createSchedule,
  createSpecialtyAlias,
  fetchAdminDoctors,
  fetchAdminHospitals,
  fetchAdminRevisions,
  fetchAdminSpecialtyAliases,
  suppressDoctorOptOut,
  updateDoctor,
  updateHospital,
  updateSchedule,
  upsertAffiliation,
  verifyDoctor,
} from './api'
import {
  AffiliationsAndSchedulesDialog,
  DoctorFormDialog,
  SuppressDoctorDialog,
  VerifySlmcDialog,
} from './doctor-dialogs'
import { HospitalFormDialog } from './hospital-form-dialog'
import { validateAliasForm } from './validation'
import { fetchSpecialties } from '@/features/directory/api'
import {
  formatDateShort,
  getHospitalDisplayName,
  getSpecialtyName,
} from '@/features/directory/formatters'
import type {
  CatalogEntityType,
  CatalogRevisionAction,
  DoctorProfile,
  Hospital,
  PublicationStatus,
} from '@/features/directory/types'
import { VerificationBadge } from '@/features/directory/verification-badge'
import { ApiError } from '@/lib/api-client'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Spinner } from '@/components/ui/spinner'

type AdminTab = 'doctors' | 'hospitals' | 'specialties' | 'history'

const SELECT_CLASS =
  'flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm shadow-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50'

function formatPublicationStatus(status: PublicationStatus): {
  label: string
  variant: 'secondary' | 'outline' | 'destructive'
} {
  switch (status) {
    case 'active':
      return { label: 'Published', variant: 'secondary' }
    case 'hidden':
      return { label: 'Hidden', variant: 'outline' }
    case 'suppressed_opt_out':
      return { label: 'Opt-Out Removed', variant: 'destructive' }
  }
}

function formatRevisionAction(action: CatalogRevisionAction): string {
  switch (action) {
    case 'create':
      return 'Created'
    case 'update':
      return 'Updated'
    case 'verify':
      return 'SLMC Verified'
    case 'merge':
      return 'Merged'
    case 'suppress_opt_out':
      return 'Opt-Out Removed'
    case 'deactivate':
      return 'Deactivated'
  }
}

function formatEntityTypeLabel(entityType: CatalogEntityType): string {
  switch (entityType) {
    case 'doctor':
      return 'Doctor'
    case 'hospital':
      return 'Hospital'
    case 'doctor_hospital':
      return 'Hospital Link'
    case 'published_schedule':
      return 'Published Schedule'
    case 'specialty':
      return 'Specialty'
    case 'specialty_alias':
      return 'Alternate Name'
  }
}

function getErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    return error.detail
  }
  if (error instanceof Error) {
    return error.message
  }
  return 'Something went wrong. Please try again.'
}

export function AdminCatalogPage() {
  const queryClient = useQueryClient()
  const [activeTab, setActiveTab] = useState<AdminTab>('doctors')
  const [notice, setNotice] = useState<string | null>(null)
  const [dialogError, setDialogError] = useState<string | null>(null)

  // Doctors filter state
  const [doctorQuery, setDoctorQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState<'' | PublicationStatus>('')

  // Doctor dialogs state
  const [doctorFormOpen, setDoctorFormOpen] = useState(false)
  const [editingDoctor, setEditingDoctor] = useState<DoctorProfile | null>(null)
  const [verifyingDoctor, setVerifyingDoctor] = useState<DoctorProfile | null>(
    null,
  )
  const [suppressingDoctor, setSuppressingDoctor] =
    useState<DoctorProfile | null>(null)
  const [managingSchedulesDoctorId, setManagingSchedulesDoctorId] = useState<
    string | null
  >(null)

  // Hospital dialog state
  const [hospitalFormOpen, setHospitalFormOpen] = useState(false)
  const [editingHospital, setEditingHospital] = useState<Hospital | null>(null)

  // Specialty alias form state
  const [aliasSpecialtyCode, setAliasSpecialtyCode] = useState('')
  const [aliasText, setAliasText] = useState('')
  const [aliasSourceHint, setAliasSourceHint] = useState('')
  const [aliasReason, setAliasReason] = useState(
    'Added common Sri Lankan hospital specialty label',
  )
  const [aliasErrors, setAliasErrors] = useState<
    Record<string, string | undefined>
  >({})

  const specialtiesQuery = useQuery({
    queryKey: ['catalog', 'specialties'],
    queryFn: fetchSpecialties,
    staleTime: 5 * 60 * 1000,
  })

  const doctorsQuery = useQuery({
    queryKey: ['catalog', 'admin', 'doctors', doctorQuery, statusFilter],
    queryFn: () =>
      fetchAdminDoctors({
        q: doctorQuery || undefined,
        publicationStatus: statusFilter || undefined,
      }),
  })

  const hospitalsQuery = useQuery({
    queryKey: ['catalog', 'admin', 'hospitals'],
    queryFn: fetchAdminHospitals,
  })

  const aliasesQuery = useQuery({
    queryKey: ['catalog', 'admin', 'specialty-aliases'],
    queryFn: () => fetchAdminSpecialtyAliases(),
    enabled: activeTab === 'specialties',
  })

  const revisionsQuery = useQuery({
    queryKey: ['catalog', 'admin', 'revisions'],
    queryFn: () => fetchAdminRevisions({ limit: 50 }),
    enabled: activeTab === 'history',
  })

  async function invalidateCatalogQueries() {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ['catalog'] }),
    ])
  }

  const createDoctorMutation = useMutation({
    mutationFn: createDoctor,
    onSuccess: async (created) => {
      setDialogError(null)
      setDoctorFormOpen(false)
      setNotice(`Added ${created.canonicalName} to the directory.`)
      await invalidateCatalogQueries()
    },
    onError: (err) => setDialogError(getErrorMessage(err)),
  })

  const updateDoctorMutation = useMutation({
    mutationFn: ({
      doctorId,
      payload,
    }: {
      doctorId: string
      payload: Parameters<typeof updateDoctor>[1]
    }) => updateDoctor(doctorId, payload),
    onSuccess: async (updated) => {
      setDialogError(null)
      setDoctorFormOpen(false)
      setEditingDoctor(null)
      setNotice(`Saved updates for ${updated.canonicalName}.`)
      await invalidateCatalogQueries()
    },
    onError: (err) => setDialogError(getErrorMessage(err)),
  })

  const verifyDoctorMutation = useMutation({
    mutationFn: ({
      doctorId,
      payload,
    }: {
      doctorId: string
      payload: Parameters<typeof verifyDoctor>[1]
    }) => verifyDoctor(doctorId, payload),
    onSuccess: async (verified) => {
      setDialogError(null)
      setVerifyingDoctor(null)
      setNotice(
        `SLMC verification recorded for ${verified.canonicalName} (${verified.slmcNumber ?? 'verified'}).`,
      )
      await invalidateCatalogQueries()
    },
    onError: (err) => setDialogError(getErrorMessage(err)),
  })

  const suppressDoctorMutation = useMutation({
    mutationFn: ({ doctorId, reason }: { doctorId: string; reason: string }) =>
      suppressDoctorOptOut(doctorId, { reason }),
    onSuccess: async (suppressed) => {
      setDialogError(null)
      setSuppressingDoctor(null)
      setNotice(
        `${suppressed.canonicalName} has been removed from public search under privacy opt-out.`,
      )
      await invalidateCatalogQueries()
    },
    onError: (err) => setDialogError(getErrorMessage(err)),
  })

  const upsertAffiliationMutation = useMutation({
    mutationFn: ({
      doctorId,
      payload,
    }: {
      doctorId: string
      payload: Parameters<typeof upsertAffiliation>[1]
    }) => upsertAffiliation(doctorId, payload),
    onSuccess: async () => {
      setDialogError(null)
      setNotice('Hospital affiliation saved.')
      await invalidateCatalogQueries()
    },
    onError: (err) => setDialogError(getErrorMessage(err)),
  })

  const createScheduleMutation = useMutation({
    mutationFn: ({
      affiliationId,
      payload,
    }: {
      affiliationId: string
      payload: Parameters<typeof createSchedule>[1]
    }) => createSchedule(affiliationId, payload),
    onSuccess: async () => {
      setDialogError(null)
      setNotice('Published schedule added.')
      await invalidateCatalogQueries()
    },
    onError: (err) => setDialogError(getErrorMessage(err)),
  })

  const updateScheduleMutation = useMutation({
    mutationFn: ({
      scheduleId,
      payload,
    }: {
      scheduleId: string
      payload: Parameters<typeof updateSchedule>[1]
    }) => updateSchedule(scheduleId, payload),
    onSuccess: async () => {
      setDialogError(null)
      setNotice('Published schedule updated.')
      await invalidateCatalogQueries()
    },
    onError: (err) => setDialogError(getErrorMessage(err)),
  })

  const createHospitalMutation = useMutation({
    mutationFn: createHospital,
    onSuccess: async (created) => {
      setDialogError(null)
      setHospitalFormOpen(false)
      setNotice(`Added ${getHospitalDisplayName(created)}.`)
      await invalidateCatalogQueries()
    },
    onError: (err) => setDialogError(getErrorMessage(err)),
  })

  const updateHospitalMutation = useMutation({
    mutationFn: ({
      hospitalId,
      payload,
    }: {
      hospitalId: string
      payload: Parameters<typeof updateHospital>[1]
    }) => updateHospital(hospitalId, payload),
    onSuccess: async (updated) => {
      setDialogError(null)
      setHospitalFormOpen(false)
      setEditingHospital(null)
      setNotice(`Saved updates for ${getHospitalDisplayName(updated)}.`)
      await invalidateCatalogQueries()
    },
    onError: (err) => setDialogError(getErrorMessage(err)),
  })

  const createAliasMutation = useMutation({
    mutationFn: createSpecialtyAlias,
    onSuccess: async (created) => {
      setAliasText('')
      setAliasSourceHint('')
      setAliasErrors({})
      const matchedSpec = specialtiesQuery.data?.find(
        (s) => s.code === created.specialtyCode,
      )
      const specialtyLabel = matchedSpec
        ? getSpecialtyName(matchedSpec)
        : created.specialtyCode
      setNotice(
        `Added alternate name "${created.alias}" for ${specialtyLabel}.`,
      )
      await invalidateCatalogQueries()
    },
    onError: (err) => setAliasErrors({ alias: getErrorMessage(err) }),
  })

  const forbiddenError = [
    doctorsQuery.error,
    hospitalsQuery.error,
    aliasesQuery.error,
    revisionsQuery.error,
  ].find((e) => e instanceof ApiError && (e.status === 401 || e.status === 403))

  if (forbiddenError) {
    return (
      <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col justify-center px-6 py-12">
        <Card className="border-destructive/30">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-destructive">
              <Lock className="size-4" aria-hidden="true" />
              Access restricted
            </CardTitle>
            <CardDescription>
              Only Catalog Administrators can manage doctor profiles, hospitals,
              and published schedules.
            </CardDescription>
          </CardHeader>
        </Card>
      </main>
    )
  }

  const specialties = specialtiesQuery.data ?? []
  const specialtyNameByCode = new Map(
    specialties.map((spec) => [spec.code, getSpecialtyName(spec)]),
  )
  const doctors = doctorsQuery.data ?? []
  const hospitals = hospitalsQuery.data ?? []
  const aliases = aliasesQuery.data ?? []
  const revisions = revisionsQuery.data ?? []

  const managingSchedulesDoctor =
    managingSchedulesDoctorId !== null
      ? (doctors.find((d) => d.id === managingSchedulesDoctorId) ?? null)
      : null

  async function handleCreateAliasSubmit(event: React.FormEvent) {
    event.preventDefault()
    const errs = validateAliasForm({
      specialtyCode: aliasSpecialtyCode,
      alias: aliasText,
      sourceHint: aliasSourceHint,
      reason: aliasReason,
    })
    if (Object.keys(errs).length > 0) {
      setAliasErrors(errs)
      return
    }
    setAliasErrors({})
    await createAliasMutation.mutateAsync({
      specialtyCode: aliasSpecialtyCode,
      alias: aliasText.trim(),
      sourceHint: aliasSourceHint.trim() || null,
      reason: aliasReason.trim(),
    })
  }

  return (
    <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-6 px-6 py-8">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-1">
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            Catalog Administration
          </h1>
          <p className="text-sm text-muted-foreground">
            Manage doctor profiles, SLMC registrations, hospitals, published
            clinic schedules, and privacy opt-out requests.
          </p>
        </div>
      </header>

      {/* Tabs */}
      <div
        role="tablist"
        aria-label="Catalog administration sections"
        className="flex flex-wrap items-center gap-1 border-b border-border"
      >
        {(
          [
            {
              id: 'doctors',
              label: `Doctors (${doctors.length})`,
              icon: UserRound,
            },
            {
              id: 'hospitals',
              label: `Hospitals (${hospitals.length})`,
              icon: Building2,
            },
            {
              id: 'specialties',
              label: 'Specialties & Alternate Names',
              icon: Tag,
            },
            {
              id: 'history',
              label: 'Change History',
              icon: History,
            },
          ] as const
        ).map((tab) => {
          const Icon = tab.icon
          const selected = activeTab === tab.id
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={selected}
              onClick={() => setActiveTab(tab.id)}
              className={`inline-flex items-center gap-1.5 border-b-2 px-4 py-2.5 text-sm font-medium transition-colors ${
                selected
                  ? 'border-primary text-primary'
                  : 'border-transparent text-muted-foreground hover:text-foreground'
              }`}
            >
              <Icon className="size-3.5" aria-hidden="true" />
              {tab.label}
            </button>
          )
        })}
      </div>

      {notice ? (
        <div
          role="status"
          className="flex items-center justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-950 dark:border-emerald-900/60 dark:bg-emerald-950/40 dark:text-emerald-100"
        >
          <span className="flex items-center gap-2">
            <CheckCircle2 className="size-4 shrink-0" aria-hidden="true" />
            {notice}
          </span>
          <button
            type="button"
            onClick={() => setNotice(null)}
            className="text-xs underline"
          >
            Dismiss
          </button>
        </div>
      ) : null}

      {/* TAB 1: DOCTORS */}
      {activeTab === 'doctors' ? (
        <section aria-label="Manage doctors" className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative w-64">
                <Search
                  className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-muted-foreground"
                  aria-hidden="true"
                />
                <Input
                  type="search"
                  aria-label="Search doctors"
                  placeholder="Search by name or SLMC number..."
                  value={doctorQuery}
                  onChange={(e) => setDoctorQuery(e.target.value)}
                  className="pl-8"
                />
              </div>

              <label htmlFor="admin-status-filter" className="sr-only">
                Visibility status
              </label>
              <select
                id="admin-status-filter"
                value={statusFilter}
                onChange={(e) =>
                  setStatusFilter(e.target.value as '' | PublicationStatus)
                }
                className="h-9 rounded-md border border-input bg-background px-3 text-sm"
              >
                <option value="">All statuses</option>
                <option value="active">Published</option>
                <option value="hidden">Hidden</option>
                <option value="suppressed_opt_out">Opt-Out Removed</option>
              </select>
            </div>

            <Button
              type="button"
              onClick={() => {
                setDialogError(null)
                setEditingDoctor(null)
                setDoctorFormOpen(true)
              }}
            >
              <Plus className="mr-1.5 size-4" aria-hidden="true" />
              Add Doctor
            </Button>
          </div>

          {doctorsQuery.isLoading ? (
            <div className="flex items-center gap-2 py-12 text-sm text-muted-foreground">
              <Spinner className="size-4" />
              <span>Loading doctor profiles...</span>
            </div>
          ) : doctors.length === 0 ? (
            <Card>
              <CardContent className="py-10 text-center text-sm text-muted-foreground">
                No doctor profiles match your current filter.
              </CardContent>
            </Card>
          ) : (
            <div className="space-y-3">
              {doctors.map((doc) => {
                const pubBadge = formatPublicationStatus(doc.publicationStatus)
                const verifiedDate = formatDateShort(doc.verifiedAt)
                const isOptedOut =
                  doc.publicationStatus === 'suppressed_opt_out'

                return (
                  <Card key={doc.id} data-testid="admin-doctor-row">
                    <CardContent className="flex flex-col gap-4 py-4 lg:flex-row lg:items-center lg:justify-between">
                      <div className="space-y-1.5">
                        <div className="flex flex-wrap items-center gap-2">
                          <h2 className="text-base font-semibold text-foreground">
                            {doc.canonicalName}
                          </h2>
                          <VerificationBadge
                            status={doc.effectiveVerificationStatus}
                            label={doc.verificationBadgeLabel}
                            slmcRegisterType={doc.slmcRegisterType}
                          />
                          <Badge variant={pubBadge.variant}>
                            {pubBadge.label}
                          </Badge>
                        </div>

                        <p className="text-xs text-muted-foreground">
                          {[doc.title, doc.qualificationsText]
                            .filter(Boolean)
                            .join(' · ') || 'No title or qualifications listed'}
                        </p>

                        <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                          {doc.specialties.map((link) => (
                            <Badge
                              key={link.specialty.id}
                              variant="outline"
                              className="text-[11px]"
                            >
                              {getSpecialtyName(link.specialty)}
                              {link.isPrimary ? ' ★' : ''}
                            </Badge>
                          ))}
                          {doc.slmcNumber ? (
                            <span>SLMC: {doc.slmcNumber}</span>
                          ) : null}
                          {verifiedDate ? (
                            <span>· Verified on {verifiedDate}</span>
                          ) : null}
                          <span>
                            · {doc.affiliations.length}{' '}
                            {doc.affiliations.length === 1
                              ? 'hospital'
                              : 'hospitals'}
                          </span>
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => {
                            setDialogError(null)
                            setEditingDoctor(doc)
                            setDoctorFormOpen(true)
                          }}
                        >
                          <Edit3
                            className="mr-1.5 size-3.5"
                            aria-hidden="true"
                          />
                          Edit
                        </Button>

                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          disabled={isOptedOut}
                          onClick={() => {
                            setDialogError(null)
                            setVerifyingDoctor(doc)
                          }}
                        >
                          <ShieldCheck
                            className="mr-1.5 size-3.5 text-emerald-700"
                            aria-hidden="true"
                          />
                          Verify SLMC
                        </Button>

                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          disabled={isOptedOut}
                          onClick={() => {
                            setDialogError(null)
                            setManagingSchedulesDoctorId(doc.id)
                          }}
                        >
                          <CalendarClock
                            className="mr-1.5 size-3.5"
                            aria-hidden="true"
                          />
                          Hospitals &amp; Schedules
                        </Button>

                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          className="text-destructive hover:bg-destructive/10 hover:text-destructive"
                          disabled={isOptedOut}
                          onClick={() => {
                            setDialogError(null)
                            setSuppressingDoctor(doc)
                          }}
                        >
                          <Ban className="mr-1.5 size-3.5" aria-hidden="true" />
                          Opt-Out Removal
                        </Button>
                      </div>
                    </CardContent>
                  </Card>
                )
              })}
            </div>
          )}
        </section>
      ) : null}

      {/* TAB 2: HOSPITALS */}
      {activeTab === 'hospitals' ? (
        <section aria-label="Manage hospitals" className="space-y-4">
          <div className="flex items-center justify-between gap-3">
            <p className="text-sm text-muted-foreground">
              Maintain private hospitals, branches, map locations, and official
              channeling websites.
            </p>
            <Button
              type="button"
              onClick={() => {
                setDialogError(null)
                setEditingHospital(null)
                setHospitalFormOpen(true)
              }}
            >
              <Plus className="mr-1.5 size-4" aria-hidden="true" />
              Add Hospital
            </Button>
          </div>

          {hospitalsQuery.isLoading ? (
            <div className="flex items-center gap-2 py-12 text-sm text-muted-foreground">
              <Spinner className="size-4" />
              <span>Loading hospitals...</span>
            </div>
          ) : (
            <div className="grid gap-3 md:grid-cols-2">
              {hospitals.map((hosp) => (
                <Card key={hosp.id}>
                  <CardContent className="flex items-start justify-between gap-3 py-4">
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <h2 className="text-sm font-semibold">
                          {getHospitalDisplayName(hosp)}
                        </h2>
                        {!hosp.isActive ? (
                          <Badge variant="outline">Inactive</Badge>
                        ) : null}
                      </div>
                      {hosp.address ? (
                        <p className="text-xs text-muted-foreground">
                          {hosp.address}
                        </p>
                      ) : null}
                      <p className="text-xs text-muted-foreground">
                        {[hosp.city, hosp.district, hosp.province]
                          .filter(Boolean)
                          .join(', ') || 'Location not set'}
                      </p>
                      {hosp.phone ? (
                        <p className="text-xs text-muted-foreground">
                          Phone: {hosp.phone}
                        </p>
                      ) : null}
                    </div>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        setDialogError(null)
                        setEditingHospital(hosp)
                        setHospitalFormOpen(true)
                      }}
                    >
                      <Edit3 className="mr-1.5 size-3.5" aria-hidden="true" />
                      Edit
                    </Button>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </section>
      ) : null}

      {/* TAB 3: SPECIALTIES & ALTERNATE NAMES */}
      {activeTab === 'specialties' ? (
        <section
          aria-label="Manage specialty alternate names"
          className="grid gap-6 lg:grid-cols-12"
        >
          <Card className="lg:col-span-5">
            <CardHeader>
              <CardTitle className="text-base">
                Add Alternate Specialty Name
              </CardTitle>
              <CardDescription>
                Map common Sri Lankan abbreviations or hospital labels (such as
                &ldquo;VP&rdquo;, &ldquo;VOG&rdquo;, or &ldquo;Heart
                Specialist&rdquo;) to a standard specialty.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form
                onSubmit={(e) => void handleCreateAliasSubmit(e)}
                className="space-y-3.5"
              >
                <div className="space-y-1">
                  <label
                    htmlFor="alias-specialty-select"
                    className="text-xs font-medium"
                  >
                    Standard specialty *
                  </label>
                  <select
                    id="alias-specialty-select"
                    value={aliasSpecialtyCode}
                    onChange={(e) => setAliasSpecialtyCode(e.target.value)}
                    className={SELECT_CLASS}
                  >
                    <option value="">Choose a specialty...</option>
                    {specialties.map((spec) => (
                      <option key={spec.id} value={spec.code}>
                        {getSpecialtyName(spec)}
                      </option>
                    ))}
                  </select>
                  {aliasErrors.specialtyCode ? (
                    <p role="alert" className="text-xs text-destructive">
                      {aliasErrors.specialtyCode}
                    </p>
                  ) : null}
                </div>

                <div className="space-y-1">
                  <label
                    htmlFor="alias-text-input"
                    className="text-xs font-medium"
                  >
                    Alternate name or abbreviation *
                  </label>
                  <Input
                    id="alias-text-input"
                    value={aliasText}
                    onChange={(e) => setAliasText(e.target.value)}
                    placeholder="e.g. Consultant Heart Specialist"
                  />
                  {aliasErrors.alias ? (
                    <p role="alert" className="text-xs text-destructive">
                      {aliasErrors.alias}
                    </p>
                  ) : null}
                </div>

                <div className="space-y-1">
                  <label
                    htmlFor="alias-source-hint"
                    className="text-xs font-medium"
                  >
                    Hospital or source note (optional)
                  </label>
                  <Input
                    id="alias-source-hint"
                    value={aliasSourceHint}
                    onChange={(e) => setAliasSourceHint(e.target.value)}
                    placeholder="e.g. Durdans directory"
                  />
                </div>

                <div className="space-y-1">
                  <label
                    htmlFor="alias-reason-input"
                    className="text-xs font-medium"
                  >
                    Reason for change *
                  </label>
                  <Input
                    id="alias-reason-input"
                    value={aliasReason}
                    onChange={(e) => setAliasReason(e.target.value)}
                  />
                  {aliasErrors.reason ? (
                    <p role="alert" className="text-xs text-destructive">
                      {aliasErrors.reason}
                    </p>
                  ) : null}
                </div>

                <Button
                  type="submit"
                  disabled={createAliasMutation.isPending}
                  className="w-full"
                >
                  {createAliasMutation.isPending
                    ? 'Saving...'
                    : 'Add Alternate Name'}
                </Button>
              </form>
            </CardContent>
          </Card>

          <Card className="lg:col-span-7">
            <CardHeader>
              <CardTitle className="text-base">
                Recognised Alternate Names ({aliases.length})
              </CardTitle>
              <CardDescription>
                {specialties.length} standard specialties are active in the
                directory.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {aliasesQuery.isLoading ? (
                <div className="flex items-center gap-2 py-8 text-sm text-muted-foreground">
                  <Spinner className="size-4" />
                  <span>Loading alternate names...</span>
                </div>
              ) : (
                <div className="max-h-96 space-y-1.5 overflow-y-auto pr-1">
                  {aliases.map((item) => (
                    <div
                      key={item.id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border/70 px-3 py-2 text-xs"
                    >
                      <span className="font-medium text-foreground">
                        {item.alias}
                      </span>
                      <div className="flex items-center gap-2">
                        {item.sourceHint ? (
                          <span className="text-muted-foreground">
                            ({item.sourceHint})
                          </span>
                        ) : null}
                        <Badge variant="secondary">
                          {specialtyNameByCode.get(item.specialtyCode) ??
                            item.specialtyCode}
                        </Badge>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </section>
      ) : null}

      {/* TAB 4: CHANGE HISTORY */}
      {activeTab === 'history' ? (
        <section aria-label="Catalog change history" className="space-y-3">
          <p className="text-sm text-muted-foreground">
            Every creation, edit, SLMC verification, and privacy opt-out is
            permanently recorded below.
          </p>
          {revisionsQuery.isLoading ? (
            <div className="flex items-center gap-2 py-12 text-sm text-muted-foreground">
              <Spinner className="size-4" />
              <span>Loading change history...</span>
            </div>
          ) : revisions.length === 0 ? (
            <Card>
              <CardContent className="py-10 text-center text-sm text-muted-foreground">
                No catalog changes have been recorded yet.
              </CardContent>
            </Card>
          ) : (
            <div className="space-y-2">
              {revisions.map((rev) => (
                <Card key={rev.id} data-testid="catalog-revision-row">
                  <CardContent className="flex flex-wrap items-center justify-between gap-3 py-3 text-xs">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant="secondary">
                          {formatRevisionAction(rev.action)}
                        </Badge>
                        <Badge variant="outline">
                          {formatEntityTypeLabel(rev.entityType)}
                        </Badge>
                        <span className="font-medium text-foreground">
                          {rev.reason}
                        </span>
                      </div>
                    </div>
                    <span className="text-muted-foreground">
                      {formatDateShort(rev.createdAt) ?? rev.createdAt}
                    </span>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </section>
      ) : null}

      {/* Dialogs */}
      <DoctorFormDialog
        open={doctorFormOpen}
        doctor={editingDoctor}
        specialties={specialties}
        isSubmitting={
          createDoctorMutation.isPending || updateDoctorMutation.isPending
        }
        serverError={dialogError}
        onClose={() => {
          setDoctorFormOpen(false)
          setEditingDoctor(null)
          setDialogError(null)
        }}
        onCreate={async (payload) => {
          await createDoctorMutation.mutateAsync(payload)
        }}
        onUpdate={async (doctorId, payload) => {
          await updateDoctorMutation.mutateAsync({ doctorId, payload })
        }}
      />

      <VerifySlmcDialog
        doctor={verifyingDoctor}
        isSubmitting={verifyDoctorMutation.isPending}
        serverError={dialogError}
        onClose={() => {
          setVerifyingDoctor(null)
          setDialogError(null)
        }}
        onSubmit={async (doctorId, payload) => {
          await verifyDoctorMutation.mutateAsync({ doctorId, payload })
        }}
      />

      <SuppressDoctorDialog
        doctor={suppressingDoctor}
        isSubmitting={suppressDoctorMutation.isPending}
        serverError={dialogError}
        onClose={() => {
          setSuppressingDoctor(null)
          setDialogError(null)
        }}
        onConfirm={async (doctorId, reason) => {
          await suppressDoctorMutation.mutateAsync({ doctorId, reason })
        }}
      />

      <AffiliationsAndSchedulesDialog
        doctor={managingSchedulesDoctor}
        hospitals={hospitals}
        isSubmitting={
          upsertAffiliationMutation.isPending ||
          createScheduleMutation.isPending ||
          updateScheduleMutation.isPending
        }
        serverError={dialogError}
        onClose={() => {
          setManagingSchedulesDoctorId(null)
          setDialogError(null)
        }}
        onUpsertAffiliation={async (doctorId, payload) => {
          await upsertAffiliationMutation.mutateAsync({ doctorId, payload })
        }}
        onCreateSchedule={async (affiliationId, payload) => {
          await createScheduleMutation.mutateAsync({ affiliationId, payload })
        }}
        onToggleScheduleActive={async (scheduleId, payload) => {
          await updateScheduleMutation.mutateAsync({ scheduleId, payload })
        }}
      />

      <HospitalFormDialog
        open={hospitalFormOpen}
        hospital={editingHospital}
        isSubmitting={
          createHospitalMutation.isPending || updateHospitalMutation.isPending
        }
        serverError={dialogError}
        onClose={() => {
          setHospitalFormOpen(false)
          setEditingHospital(null)
          setDialogError(null)
        }}
        onCreate={async (payload) => {
          await createHospitalMutation.mutateAsync(payload)
        }}
        onUpdate={async (hospitalId, payload) => {
          await updateHospitalMutation.mutateAsync({ hospitalId, payload })
        }}
      />
    </main>
  )
}
