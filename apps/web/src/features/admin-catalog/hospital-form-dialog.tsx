import { useEffect, useState } from 'react'

import type { CreateHospitalPayload, UpdateHospitalPayload } from './api'
import { validateHospitalForm } from './validation'
import {
  SRI_LANKA_DISTRICTS,
  getEnglishName,
} from '@/features/directory/formatters'
import type { Hospital } from '@/features/directory/types'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'

const SELECT_CLASS =
  'flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm shadow-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50'

interface HospitalFormDialogProps {
  open: boolean
  hospital: Hospital | null
  isSubmitting: boolean
  serverError: string | null
  onClose: () => void
  onCreate: (payload: CreateHospitalPayload) => Promise<void>
  onUpdate: (
    hospitalId: string,
    payload: UpdateHospitalPayload,
  ) => Promise<void>
}

export function HospitalFormDialog({
  open,
  hospital,
  isSubmitting,
  serverError,
  onClose,
  onCreate,
  onUpdate,
}: HospitalFormDialogProps) {
  const isEditing = hospital !== null
  const [nameEn, setNameEn] = useState('')
  const [branchName, setBranchName] = useState('')
  const [address, setAddress] = useState('')
  const [city, setCity] = useState('')
  const [district, setDistrict] = useState('')
  const [province, setProvince] = useState('')
  const [latitude, setLatitude] = useState('')
  const [longitude, setLongitude] = useState('')
  const [phone, setPhone] = useState('')
  const [websiteUrl, setWebsiteUrl] = useState('')
  const [defaultBookingUrl, setDefaultBookingUrl] = useState('')
  const [isActive, setIsActive] = useState(true)
  const [reason, setReason] = useState('')
  const [errors, setErrors] = useState<Record<string, string | undefined>>({})

  useEffect(() => {
    if (!open) return
    if (hospital) {
      setNameEn(getEnglishName(hospital.nameI18n, ''))
      setBranchName(hospital.branchName ?? '')
      setAddress(hospital.address ?? '')
      setCity(hospital.city ?? '')
      setDistrict(hospital.district ?? '')
      setProvince(hospital.province ?? '')
      setLatitude(hospital.latitude !== null ? String(hospital.latitude) : '')
      setLongitude(
        hospital.longitude !== null ? String(hospital.longitude) : '',
      )
      setPhone(hospital.phone ?? '')
      setWebsiteUrl(hospital.websiteUrl ?? '')
      setDefaultBookingUrl(hospital.defaultBookingUrl ?? '')
      setIsActive(hospital.isActive)
      setReason('')
    } else {
      setNameEn('')
      setBranchName('')
      setAddress('')
      setCity('')
      setDistrict('Colombo')
      setProvince('Western')
      setLatitude('')
      setLongitude('')
      setPhone('')
      setWebsiteUrl('')
      setDefaultBookingUrl('')
      setIsActive(true)
      setReason('Added hospital to directory')
    }
    setErrors({})
  }, [open, hospital])

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault()
    const validationErrors = validateHospitalForm({
      nameEn,
      branchName,
      address,
      city,
      district,
      province,
      latitude,
      longitude,
      phone,
      websiteUrl,
      defaultBookingUrl,
      reason,
    })
    if (Object.keys(validationErrors).length > 0) {
      setErrors(validationErrors)
      return
    }
    setErrors({})

    const latNum = latitude.trim() !== '' ? Number(latitude) : null
    const lngNum = longitude.trim() !== '' ? Number(longitude) : null

    const basePayload = {
      nameI18n: { en: nameEn.trim(), si: null, ta: null },
      branchName: branchName.trim() || null,
      address: address.trim() || null,
      city: city.trim() || null,
      district: district.trim() || null,
      province: province.trim() || null,
      latitude: latNum,
      longitude: lngNum,
      phone: phone.trim() || null,
      websiteUrl: websiteUrl.trim() || null,
      defaultBookingUrl: defaultBookingUrl.trim() || null,
      reason: reason.trim(),
    }

    if (isEditing) {
      await onUpdate(hospital.id, { ...basePayload, isActive })
    } else {
      await onCreate(basePayload)
    }
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(nextOpen) => {
        if (!nextOpen) onClose()
      }}
    >
      <DialogContent className="max-h-[85dvh] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>
            {isEditing ? 'Edit Hospital' : 'Add New Hospital'}
          </DialogTitle>
          <DialogDescription>
            Maintain hospital address, contact details, and official channeling
            website.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-3.5">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <label
                htmlFor="admin-hospital-name"
                className="text-xs font-medium"
              >
                Hospital name *
              </label>
              <Input
                id="admin-hospital-name"
                value={nameEn}
                onChange={(e) => setNameEn(e.target.value)}
                placeholder="e.g. Lanka Hospitals"
              />
              {errors.nameEn ? (
                <p role="alert" className="text-xs text-destructive">
                  {errors.nameEn}
                </p>
              ) : null}
            </div>
            <div className="space-y-1">
              <label
                htmlFor="admin-hospital-branch"
                className="text-xs font-medium"
              >
                Branch
              </label>
              <Input
                id="admin-hospital-branch"
                value={branchName}
                onChange={(e) => setBranchName(e.target.value)}
                placeholder="e.g. Colombo 05"
              />
            </div>
          </div>

          <div className="space-y-1">
            <label
              htmlFor="admin-hospital-address"
              className="text-xs font-medium"
            >
              Street address
            </label>
            <Input
              id="admin-hospital-address"
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              placeholder="e.g. 578 Elvitigala Mawatha, Colombo 00500"
            />
          </div>

          <div className="grid gap-3 sm:grid-cols-3">
            <div className="space-y-1">
              <label
                htmlFor="admin-hospital-city"
                className="text-xs font-medium"
              >
                City
              </label>
              <Input
                id="admin-hospital-city"
                value={city}
                onChange={(e) => setCity(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <label
                htmlFor="admin-hospital-district"
                className="text-xs font-medium"
              >
                District
              </label>
              <select
                id="admin-hospital-district"
                value={district}
                onChange={(e) => setDistrict(e.target.value)}
                className={SELECT_CLASS}
              >
                <option value="">Select district...</option>
                {SRI_LANKA_DISTRICTS.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-1">
              <label
                htmlFor="admin-hospital-province"
                className="text-xs font-medium"
              >
                Province
              </label>
              <Input
                id="admin-hospital-province"
                value={province}
                onChange={(e) => setProvince(e.target.value)}
              />
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <label
                htmlFor="admin-hospital-lat"
                className="text-xs font-medium"
              >
                Latitude (map position)
              </label>
              <Input
                id="admin-hospital-lat"
                value={latitude}
                onChange={(e) => setLatitude(e.target.value)}
                placeholder="e.g. 6.8901"
              />
              {errors.latitude ? (
                <p role="alert" className="text-xs text-destructive">
                  {errors.latitude}
                </p>
              ) : null}
            </div>
            <div className="space-y-1">
              <label
                htmlFor="admin-hospital-lng"
                className="text-xs font-medium"
              >
                Longitude (map position)
              </label>
              <Input
                id="admin-hospital-lng"
                value={longitude}
                onChange={(e) => setLongitude(e.target.value)}
                placeholder="e.g. 79.8756"
              />
              {errors.longitude ? (
                <p role="alert" className="text-xs text-destructive">
                  {errors.longitude}
                </p>
              ) : null}
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <label
                htmlFor="admin-hospital-phone"
                className="text-xs font-medium"
              >
                Phone number
              </label>
              <Input
                id="admin-hospital-phone"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="+94 11 ..."
              />
            </div>
            <div className="space-y-1">
              <label
                htmlFor="admin-hospital-website"
                className="text-xs font-medium"
              >
                Official website
              </label>
              <Input
                id="admin-hospital-website"
                type="url"
                value={websiteUrl}
                onChange={(e) => setWebsiteUrl(e.target.value)}
                placeholder="https://..."
              />
            </div>
          </div>

          <div className="space-y-1">
            <label
              htmlFor="admin-hospital-booking"
              className="text-xs font-medium"
            >
              Default channeling page
            </label>
            <Input
              id="admin-hospital-booking"
              type="url"
              value={defaultBookingUrl}
              onChange={(e) => setDefaultBookingUrl(e.target.value)}
              placeholder="https://..."
            />
          </div>

          {isEditing ? (
            <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-foreground">
              <input
                type="checkbox"
                checked={isActive}
                onChange={(e) => setIsActive(e.target.checked)}
                className="size-4 accent-primary"
              />
              Active in public directory
            </label>
          ) : null}

          <div className="space-y-1">
            <label
              htmlFor="admin-hospital-reason"
              className="text-xs font-medium"
            >
              Reason for change *
            </label>
            <Textarea
              id="admin-hospital-reason"
              rows={2}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
            {errors.reason ? (
              <p role="alert" className="text-xs text-destructive">
                {errors.reason}
              </p>
            ) : null}
          </div>

          {serverError ? (
            <p role="alert" className="text-xs text-destructive">
              {serverError}
            </p>
          ) : null}

          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting
                ? 'Saving...'
                : isEditing
                  ? 'Save Changes'
                  : 'Create Hospital'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
