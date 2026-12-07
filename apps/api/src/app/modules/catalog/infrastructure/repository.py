from collections.abc import Sequence
from datetime import UTC, datetime, time
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Select, and_, case, delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.domain.errors import (
    AffiliationNotFoundError,
    DoctorNotFoundError,
    DuplicateCatalogRecordError,
    HospitalNotFoundError,
    InvalidCatalogStateError,
    ScheduleNotFoundError,
    SpecialtyNotFoundError,
)
from app.modules.catalog.domain.models import (
    CatalogEntityType,
    CatalogRevision,
    CatalogRevisionAction,
    DoctorDuplicateCandidate,
    DoctorHospitalAffiliation,
    DoctorIngestionMatch,
    DoctorProfile,
    DoctorSearchFilters,
    DoctorSearchHit,
    DoctorSearchResult,
    DoctorSpecialtyLink,
    Hospital,
    PublicationStatus,
    PublishedSchedule,
    ScheduleFreshness,
    SlmcRegisterType,
    Specialty,
    SpecialtyAlias,
    VerificationMethod,
    VerificationStatus,
)
from app.modules.catalog.domain.rules import (
    CANONICAL_SPECIALTIES,
    DEFAULT_VERIFICATION_TTL,
    STALE_SCHEDULE_MAX_AGE,
    STARTER_SPECIALTY_ALIASES,
    classify_schedule_freshness,
    compute_suppression_tombstone_hash,
    effective_verification_status,
    freshness_badge_label,
    freshness_rank,
    normalize_alias,
    normalize_name,
    verification_badge_label,
    verification_rank,
)
from app.modules.catalog.infrastructure.orm import (
    CatalogRevisionORM,
    DoctorHospitalORM,
    DoctorORM,
    DoctorSourceLinkORM,
    DoctorSpecialtyORM,
    GeographyPoint,
    HospitalORM,
    PublishedScheduleORM,
    SpecialtyAliasORM,
    SpecialtyORM,
)

AUTO_EXPAND_MIN_RESULTS = 3
AUTO_EXPAND_RADIUS_KM = 30.0


def _geog_point_expr(latitude: float, longitude: float) -> Any:
    return func.cast(
        func.ST_SetSRID(func.ST_MakePoint(longitude, latitude), 4326),
        GeographyPoint(),
    )


def _to_specialty(row: SpecialtyORM) -> Specialty:
    return Specialty(
        id=row.id,
        code=row.code,
        name_i18n=dict(row.name_i18n),
        is_active=row.is_active,
    )


def _to_hospital(
    row: HospitalORM,
    *,
    latitude: float | None,
    longitude: float | None,
) -> Hospital:
    return Hospital(
        id=row.id,
        name_i18n=dict(row.name_i18n),
        branch_name=row.branch_name,
        address=row.address,
        city=row.city,
        district=row.district,
        province=row.province,
        latitude=latitude,
        longitude=longitude,
        phone=row.phone,
        website_url=row.website_url,
        default_booking_url=row.default_booking_url,
        is_active=row.is_active,
    )


def _to_schedule(row: PublishedScheduleORM, *, now: datetime) -> PublishedSchedule:
    freshness = classify_schedule_freshness(row.last_observed_at, now)
    return PublishedSchedule(
        id=row.id,
        doctor_hospital_id=row.doctor_hospital_id,
        day_of_week=row.day_of_week,
        start_time=row.start_time,
        end_time=row.end_time,
        fee_min_lkr=row.fee_min_lkr,
        fee_max_lkr=row.fee_max_lkr,
        booking_url=row.booking_url,
        source_id=row.source_id,
        source_url=row.source_url,
        last_observed_at=row.last_observed_at,
        freshness=freshness,
        freshness_label=freshness_badge_label(freshness),
        is_active=row.is_active,
    )


def _to_revision(row: CatalogRevisionORM) -> CatalogRevision:
    return CatalogRevision(
        id=row.id,
        entity_type=CatalogEntityType(row.entity_type),
        entity_id=row.entity_id,
        action=CatalogRevisionAction(row.action),
        before_snapshot=row.before_snapshot,
        after_snapshot=row.after_snapshot,
        actor_user_id=row.actor_user_id,
        reason=row.reason,
        created_at=row.created_at,
    )


def _doctor_snapshot(row: DoctorORM) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "canonical_name": row.canonical_name,
        "normalized_name": row.normalized_name,
        "title": row.title,
        "qualifications_text": row.qualifications_text,
        "slmc_number": row.slmc_number,
        "slmc_register_type": row.slmc_register_type,
        "verification_status": row.verification_status,
        "verified_at": row.verified_at.isoformat() if row.verified_at else None,
        "verified_by_user_id": (str(row.verified_by_user_id) if row.verified_by_user_id else None),
        "verification_method": row.verification_method,
        "verification_expires_at": (
            row.verification_expires_at.isoformat() if row.verification_expires_at else None
        ),
        "publication_status": row.publication_status,
        "merged_into_doctor_id": (
            str(row.merged_into_doctor_id) if row.merged_into_doctor_id else None
        ),
    }


def _hospital_lat_lng_columns() -> tuple[Any, Any]:
    lat_col = case(
        (
            HospitalORM.location.is_not(None),
            func.ST_Y(func.ST_GeomFromWKB(func.ST_AsBinary(HospitalORM.location))),
        ),
        else_=None,
    )
    lng_col = case(
        (
            HospitalORM.location.is_not(None),
            func.ST_X(func.ST_GeomFromWKB(func.ST_AsBinary(HospitalORM.location))),
        ),
        else_=None,
    )
    return lat_col, lng_col


def _schedule_snapshot(row: PublishedScheduleORM) -> dict[str, Any]:
    return {
        "doctor_hospital_id": str(row.doctor_hospital_id),
        "day_of_week": row.day_of_week,
        "start_time": row.start_time.isoformat(),
        "end_time": row.end_time.isoformat() if row.end_time else None,
        "fee_min_lkr": row.fee_min_lkr,
        "fee_max_lkr": row.fee_max_lkr,
        "booking_url": row.booking_url,
        "last_observed_at": row.last_observed_at.isoformat(),
        "is_active": row.is_active,
    }


def _hospital_snapshot(
    row: HospitalORM,
    *,
    latitude: float | None,
    longitude: float | None,
) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "name_i18n": dict(row.name_i18n),
        "branch_name": row.branch_name,
        "address": row.address,
        "city": row.city,
        "district": row.district,
        "province": row.province,
        "latitude": latitude,
        "longitude": longitude,
        "phone": row.phone,
        "website_url": row.website_url,
        "default_booking_url": row.default_booking_url,
        "is_active": row.is_active,
    }


class CatalogRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _record_revision(
        self,
        *,
        entity_type: CatalogEntityType,
        entity_id: UUID,
        action: CatalogRevisionAction,
        before_snapshot: dict[str, Any] | None,
        after_snapshot: dict[str, Any] | None,
        actor_user_id: UUID | None,
        reason: str,
    ) -> CatalogRevisionORM:
        rev = CatalogRevisionORM(
            id=uuid4(),
            entity_type=entity_type.value,
            entity_id=entity_id,
            action=action.value,
            before_snapshot=before_snapshot,
            after_snapshot=after_snapshot,
            actor_user_id=actor_user_id,
            reason=reason,
        )
        self._session.add(rev)
        return rev

    # ------------------------------------------------------------------
    # Specialties & Aliases
    # ------------------------------------------------------------------

    async def list_specialties(self, *, active_only: bool = True) -> list[Specialty]:
        stmt = select(SpecialtyORM).order_by(SpecialtyORM.code.asc())
        if active_only:
            stmt = stmt.where(SpecialtyORM.is_active.is_(True))
        result = await self._session.execute(stmt)
        return [_to_specialty(row) for row in result.scalars().all()]

    async def list_specialty_aliases(
        self,
        *,
        specialty_code: str | None = None,
    ) -> list[SpecialtyAlias]:
        stmt = (
            select(SpecialtyAliasORM, SpecialtyORM.code)
            .join(SpecialtyORM, SpecialtyORM.id == SpecialtyAliasORM.specialty_id)
            .order_by(SpecialtyORM.code.asc(), SpecialtyAliasORM.alias.asc())
        )
        if specialty_code is not None and specialty_code.strip():
            stmt = stmt.where(func.lower(SpecialtyORM.code) == specialty_code.strip().lower())
        rows = (await self._session.execute(stmt)).all()
        return [
            SpecialtyAlias(
                id=alias_row.id,
                specialty_id=alias_row.specialty_id,
                specialty_code=spec_code,
                alias=alias_row.alias,
                normalized_alias=alias_row.normalized_alias,
                source_hint=alias_row.source_hint,
            )
            for alias_row, spec_code in rows
        ]

    async def resolve_specialty_codes(
        self, codes_or_aliases: Sequence[str]
    ) -> dict[str, Specialty]:
        cleaned_inputs = [item.strip() for item in codes_or_aliases if item.strip()]
        if not cleaned_inputs:
            return {}

        normalized_lookup = {item: normalize_alias(item) for item in cleaned_inputs}
        unique_normalized = list(set(normalized_lookup.values()))

        # Match canonical codes (case-insensitive)
        spec_stmt = select(SpecialtyORM).where(
            and_(
                SpecialtyORM.is_active.is_(True),
                func.lower(SpecialtyORM.code).in_(unique_normalized),
            )
        )
        spec_rows = (await self._session.execute(spec_stmt)).scalars().all()
        by_norm: dict[str, Specialty] = {row.code.lower(): _to_specialty(row) for row in spec_rows}

        # Match aliases for any remaining tokens
        missing = [token for token in unique_normalized if token not in by_norm]
        if missing:
            alias_stmt = (
                select(SpecialtyAliasORM.normalized_alias, SpecialtyORM)
                .join(SpecialtyORM, SpecialtyORM.id == SpecialtyAliasORM.specialty_id)
                .where(
                    and_(
                        SpecialtyORM.is_active.is_(True),
                        SpecialtyAliasORM.normalized_alias.in_(missing),
                    )
                )
            )
            for norm_alias, spec_row in (await self._session.execute(alias_stmt)).all():
                by_norm[norm_alias] = _to_specialty(spec_row)

        resolved: dict[str, Specialty] = {}
        for raw, norm in normalized_lookup.items():
            if norm in by_norm:
                resolved[raw] = by_norm[norm]
        return resolved

    async def create_specialty(
        self,
        *,
        code: str,
        name_i18n: dict[str, str | None],
        actor_user_id: UUID | None,
        reason: str,
    ) -> Specialty:
        clean_code = code.strip().lower()
        row = SpecialtyORM(
            id=uuid4(),
            code=clean_code,
            name_i18n=name_i18n,
            is_active=True,
        )
        self._session.add(row)
        try:
            await self._session.flush()
        except IntegrityError as exc:
            await self._session.rollback()
            raise DuplicateCatalogRecordError(
                f"Specialty code '{clean_code}' already exists"
            ) from exc

        await self._record_revision(
            entity_type=CatalogEntityType.SPECIALTY,
            entity_id=row.id,
            action=CatalogRevisionAction.CREATE,
            before_snapshot=None,
            after_snapshot={
                "code": row.code,
                "name_i18n": dict(row.name_i18n),
                "is_active": row.is_active,
            },
            actor_user_id=actor_user_id,
            reason=reason,
        )
        await self._session.commit()
        return _to_specialty(row)

    async def create_specialty_alias(
        self,
        *,
        specialty_code: str,
        alias: str,
        source_hint: str | None,
        actor_user_id: UUID | None,
        reason: str,
    ) -> SpecialtyAlias:
        spec = await self._session.scalar(
            select(SpecialtyORM).where(SpecialtyORM.code == specialty_code.strip().lower())
        )
        if spec is None:
            raise SpecialtyNotFoundError(f"Specialty '{specialty_code}' not found")

        norm_alias = normalize_alias(alias)
        row = SpecialtyAliasORM(
            id=uuid4(),
            specialty_id=spec.id,
            alias=alias.strip(),
            normalized_alias=norm_alias,
            source_hint=source_hint.strip() if source_hint else None,
        )
        self._session.add(row)
        try:
            await self._session.flush()
        except IntegrityError as exc:
            await self._session.rollback()
            raise DuplicateCatalogRecordError(f"Specialty alias '{alias}' already exists") from exc

        await self._record_revision(
            entity_type=CatalogEntityType.SPECIALTY_ALIAS,
            entity_id=row.id,
            action=CatalogRevisionAction.CREATE,
            before_snapshot=None,
            after_snapshot={
                "specialty_code": spec.code,
                "alias": row.alias,
                "normalized_alias": row.normalized_alias,
                "source_hint": row.source_hint,
            },
            actor_user_id=actor_user_id,
            reason=reason,
        )
        await self._session.commit()
        return SpecialtyAlias(
            id=row.id,
            specialty_id=spec.id,
            specialty_code=spec.code,
            alias=row.alias,
            normalized_alias=row.normalized_alias,
            source_hint=row.source_hint,
        )

    async def seed_canonical_specialties_and_aliases(self) -> tuple[int, int]:
        """Idempotently ensure all 19 canonical specialties and starter aliases exist."""
        existing_specs = {
            row.code: row
            for row in (await self._session.execute(select(SpecialtyORM))).scalars().all()
        }
        specs_created = 0
        for seed in CANONICAL_SPECIALTIES:
            if seed.code not in existing_specs:
                spec_row = SpecialtyORM(
                    id=uuid4(),
                    code=seed.code,
                    name_i18n={"en": seed.name_en, "si": seed.name_si, "ta": seed.name_ta},
                    is_active=True,
                )
                self._session.add(spec_row)
                existing_specs[seed.code] = spec_row
                specs_created += 1
        await self._session.flush()

        existing_aliases = set(
            (await self._session.execute(select(SpecialtyAliasORM.normalized_alias)))
            .scalars()
            .all()
        )
        aliases_created = 0
        for alias_seed in STARTER_SPECIALTY_ALIASES:
            norm = normalize_alias(alias_seed.alias)
            if norm not in existing_aliases:
                target_spec = existing_specs[alias_seed.specialty_code]
                self._session.add(
                    SpecialtyAliasORM(
                        id=uuid4(),
                        specialty_id=target_spec.id,
                        alias=alias_seed.alias,
                        normalized_alias=norm,
                        source_hint=alias_seed.source_hint,
                    )
                )
                existing_aliases.add(norm)
                aliases_created += 1

        await self._session.commit()
        return specs_created, aliases_created

    # ------------------------------------------------------------------
    # Hospitals
    # ------------------------------------------------------------------

    def _hospital_select_with_coords(self) -> Select[HospitalORM, Any, Any]:
        lat_col, lng_col = _hospital_lat_lng_columns()
        return select(HospitalORM, lat_col, lng_col)

    async def list_hospitals(
        self,
        *,
        district: str | None = None,
        city: str | None = None,
        active_only: bool = True,
    ) -> list[Hospital]:
        stmt = self._hospital_select_with_coords()
        if active_only:
            stmt = stmt.where(HospitalORM.is_active.is_(True))
        if district:
            stmt = stmt.where(func.lower(HospitalORM.district) == district.strip().lower())
        if city:
            stmt = stmt.where(func.lower(HospitalORM.city) == city.strip().lower())
        stmt = stmt.order_by(HospitalORM.name_i18n["en"].astext.asc(), HospitalORM.id.asc())
        rows = (await self._session.execute(stmt)).all()
        return [
            _to_hospital(
                h,
                latitude=float(lat) if lat is not None else None,
                longitude=float(lng) if lng is not None else None,
            )
            for h, lat, lng in rows
        ]

    async def get_hospital_by_id(self, hospital_id: UUID) -> Hospital | None:
        stmt = self._hospital_select_with_coords().where(HospitalORM.id == hospital_id)
        row = (await self._session.execute(stmt)).first()
        if row is None:
            return None
        h, lat, lng = row
        return _to_hospital(
            h,
            latitude=float(lat) if lat is not None else None,
            longitude=float(lng) if lng is not None else None,
        )

    async def create_hospital(
        self,
        *,
        name_i18n: dict[str, str | None],
        branch_name: str | None,
        address: str | None,
        city: str | None,
        district: str | None,
        province: str | None,
        latitude: float | None,
        longitude: float | None,
        phone: str | None,
        website_url: str | None,
        default_booking_url: str | None,
        actor_user_id: UUID | None,
        reason: str,
        hospital_id: UUID | None = None,
    ) -> Hospital:
        if (latitude is None) != (longitude is None):
            raise InvalidCatalogStateError(
                "latitude and longitude must both be provided or omitted"
            )

        row = HospitalORM(
            id=hospital_id or uuid4(),
            name_i18n=name_i18n,
            branch_name=branch_name,
            address=address,
            city=city,
            district=district,
            province=province,
            location=(
                _geog_point_expr(latitude, longitude)
                if latitude is not None and longitude is not None
                else None
            ),
            phone=phone,
            website_url=website_url,
            default_booking_url=default_booking_url,
            is_active=True,
        )
        self._session.add(row)
        await self._session.flush()
        await self._record_revision(
            entity_type=CatalogEntityType.HOSPITAL,
            entity_id=row.id,
            action=CatalogRevisionAction.CREATE,
            before_snapshot=None,
            after_snapshot=_hospital_snapshot(row, latitude=latitude, longitude=longitude),
            actor_user_id=actor_user_id,
            reason=reason,
        )
        await self._session.commit()
        hospital = await self.get_hospital_by_id(row.id)
        assert hospital is not None
        return hospital

    async def update_hospital(
        self,
        hospital_id: UUID,
        *,
        updates: dict[str, Any],
        actor_user_id: UUID | None,
        reason: str,
    ) -> Hospital:
        existing = await self.get_hospital_by_id(hospital_id)
        if existing is None:
            raise HospitalNotFoundError(f"Hospital '{hospital_id}' not found")
        row = await self._session.get(HospitalORM, hospital_id)
        assert row is not None

        before = _hospital_snapshot(row, latitude=existing.latitude, longitude=existing.longitude)

        new_lat = existing.latitude
        new_lng = existing.longitude
        if "latitude" in updates or "longitude" in updates:
            lat = updates.pop("latitude", existing.latitude)
            lng = updates.pop("longitude", existing.longitude)
            if (lat is None) != (lng is None):
                raise InvalidCatalogStateError(
                    "latitude and longitude must both be provided or omitted"
                )
            row.location = (
                _geog_point_expr(lat, lng) if lat is not None and lng is not None else None
            )
            new_lat, new_lng = lat, lng

        for field_name, val in updates.items():
            if hasattr(row, field_name):
                setattr(row, field_name, val)

        await self._session.flush()
        await self._record_revision(
            entity_type=CatalogEntityType.HOSPITAL,
            entity_id=row.id,
            action=CatalogRevisionAction.UPDATE,
            before_snapshot=before,
            after_snapshot=_hospital_snapshot(row, latitude=new_lat, longitude=new_lng),
            actor_user_id=actor_user_id,
            reason=reason,
        )
        await self._session.commit()
        updated = await self.get_hospital_by_id(row.id)
        assert updated is not None
        return updated

    # ------------------------------------------------------------------
    # Doctors, Affiliations, Schedules & Hydration
    # ------------------------------------------------------------------

    async def _hydrate_doctors(
        self,
        doctor_rows: Sequence[DoctorORM],
        *,
        now: datetime,
        distance_by_hospital_id: dict[UUID, float] | None = None,
        include_expired_schedules: bool = False,
        include_inactive_schedules: bool = False,
    ) -> list[DoctorProfile]:
        if not doctor_rows:
            return []

        doctor_ids = [d.id for d in doctor_rows]

        # Specialties
        spec_stmt = (
            select(DoctorSpecialtyORM.doctor_id, DoctorSpecialtyORM.is_primary, SpecialtyORM)
            .join(SpecialtyORM, SpecialtyORM.id == DoctorSpecialtyORM.specialty_id)
            .where(DoctorSpecialtyORM.doctor_id.in_(doctor_ids))
            .order_by(DoctorSpecialtyORM.is_primary.desc(), SpecialtyORM.code.asc())
        )
        specs_by_doc: dict[UUID, list[DoctorSpecialtyLink]] = {did: [] for did in doctor_ids}
        for doc_id, is_primary, spec_row in (await self._session.execute(spec_stmt)).all():
            specs_by_doc[doc_id].append(
                DoctorSpecialtyLink(specialty=_to_specialty(spec_row), is_primary=is_primary)
            )

        # Affiliations + Hospitals
        lat_col, lng_col = _hospital_lat_lng_columns()
        aff_stmt = (
            select(DoctorHospitalORM, HospitalORM, lat_col, lng_col)
            .join(HospitalORM, HospitalORM.id == DoctorHospitalORM.hospital_id)
            .where(
                and_(
                    DoctorHospitalORM.doctor_id.in_(doctor_ids),
                    DoctorHospitalORM.is_active.is_(True),
                    HospitalORM.is_active.is_(True),
                )
            )
            .order_by(HospitalORM.name_i18n["en"].astext.asc(), DoctorHospitalORM.id.asc())
        )
        aff_rows = (await self._session.execute(aff_stmt)).all()
        aff_ids = [aff.id for aff, _, _, _ in aff_rows]

        # Published Schedules
        schedules_by_aff: dict[UUID, list[PublishedSchedule]] = {aid: [] for aid in aff_ids}
        if aff_ids:
            sched_conditions = [PublishedScheduleORM.doctor_hospital_id.in_(aff_ids)]
            if not include_inactive_schedules:
                sched_conditions.append(PublishedScheduleORM.is_active.is_(True))
            sched_stmt = (
                select(PublishedScheduleORM)
                .where(and_(*sched_conditions))
                .order_by(
                    PublishedScheduleORM.day_of_week.asc(),
                    PublishedScheduleORM.start_time.asc(),
                    PublishedScheduleORM.id.asc(),
                )
            )
            for s_row in (await self._session.execute(sched_stmt)).scalars().all():
                sched = _to_schedule(s_row, now=now)
                if (
                    not include_expired_schedules
                    and sched.freshness == ScheduleFreshness.HIDDEN_EXPIRED
                ):
                    continue
                schedules_by_aff[s_row.doctor_hospital_id].append(sched)

        affs_by_doc: dict[UUID, list[DoctorHospitalAffiliation]] = {did: [] for did in doctor_ids}
        for aff_row, hosp_row, lat, lng in aff_rows:
            hosp = _to_hospital(
                hosp_row,
                latitude=float(lat) if lat is not None else None,
                longitude=float(lng) if lng is not None else None,
            )
            vis_schedules = tuple(schedules_by_aff[aff_row.id])
            dist_km = (
                round(distance_by_hospital_id[hosp.id], 2)
                if distance_by_hospital_id and hosp.id in distance_by_hospital_id
                else None
            )
            notice = None if vis_schedules else "Check hospital for current schedule"
            affs_by_doc[aff_row.doctor_id].append(
                DoctorHospitalAffiliation(
                    id=aff_row.id,
                    doctor_id=aff_row.doctor_id,
                    hospital=hosp,
                    booking_url=aff_row.booking_url or hosp.default_booking_url,
                    consultation_notes=aff_row.consultation_notes,
                    source_id=aff_row.source_id,
                    source_label=aff_row.source_label or hosp.name_i18n.get("en"),
                    source_url=aff_row.source_url,
                    last_observed_at=aff_row.last_observed_at,
                    is_active=aff_row.is_active,
                    schedules=vis_schedules,
                    distance_km=dist_km,
                    schedule_notice=notice,
                )
            )

        profiles: list[DoctorProfile] = []
        for d in doctor_rows:
            raw_status = VerificationStatus(d.verification_status)
            eff_status = effective_verification_status(raw_status, d.verification_expires_at, now)
            affs = tuple(affs_by_doc[d.id])
            source_hosp_name = (
                affs[0].source_label or affs[0].hospital.name_i18n.get("en") if affs else None
            )
            profiles.append(
                DoctorProfile(
                    id=d.id,
                    canonical_name=d.canonical_name,
                    normalized_name=d.normalized_name,
                    title=d.title,
                    qualifications_text=d.qualifications_text,
                    photo_url=d.photo_url,
                    slmc_number=d.slmc_number,
                    slmc_register_type=(
                        SlmcRegisterType(d.slmc_register_type) if d.slmc_register_type else None
                    ),
                    verification_status=raw_status,
                    effective_verification_status=eff_status,
                    verification_badge_label=verification_badge_label(eff_status, source_hosp_name),
                    verified_at=d.verified_at,
                    verified_by_user_id=d.verified_by_user_id,
                    verification_method=(
                        VerificationMethod(d.verification_method) if d.verification_method else None
                    ),
                    verification_expires_at=d.verification_expires_at,
                    publication_status=PublicationStatus(d.publication_status),
                    merged_into_doctor_id=d.merged_into_doctor_id,
                    specialties=tuple(specs_by_doc[d.id]),
                    affiliations=affs,
                )
            )
        return profiles

    async def get_doctor_by_id(
        self,
        doctor_id: UUID,
        *,
        now: datetime | None = None,
        include_inactive: bool = False,
    ) -> DoctorProfile | None:
        ref_now = now or datetime.now(UTC)
        stmt = select(DoctorORM).where(DoctorORM.id == doctor_id)
        if not include_inactive:
            stmt = stmt.where(
                and_(
                    DoctorORM.publication_status == PublicationStatus.ACTIVE.value,
                    DoctorORM.merged_into_doctor_id.is_(None),
                )
            )
        row = await self._session.scalar(stmt)
        if row is None:
            return None
        hydrated = await self._hydrate_doctors([row], now=ref_now)
        return hydrated[0] if hydrated else None

    async def list_doctors_for_admin(
        self,
        *,
        query: str | None = None,
        publication_status: PublicationStatus | None = None,
        limit: int = 100,
        offset: int = 0,
        now: datetime | None = None,
    ) -> list[DoctorProfile]:
        ref_now = now or datetime.now(UTC)
        stmt = select(DoctorORM).where(DoctorORM.merged_into_doctor_id.is_(None))
        if publication_status is not None:
            stmt = stmt.where(DoctorORM.publication_status == publication_status.value)
        if query is not None and query.strip():
            needle = f"%{query.strip()}%"
            stmt = stmt.where(
                or_(
                    DoctorORM.canonical_name.ilike(needle),
                    DoctorORM.normalized_name.ilike(needle),
                    DoctorORM.slmc_number.ilike(needle),
                )
            )
        stmt = stmt.order_by(DoctorORM.canonical_name.asc()).offset(offset).limit(limit)
        rows = (await self._session.execute(stmt)).scalars().all()
        return await self._hydrate_doctors(
            rows,
            now=ref_now,
            include_expired_schedules=True,
            include_inactive_schedules=True,
        )

    async def get_doctors_by_ids(
        self,
        doctor_ids: Sequence[UUID],
        *,
        now: datetime | None = None,
    ) -> list[DoctorProfile]:
        if not doctor_ids:
            return []
        ref_now = now or datetime.now(UTC)
        unique_ids = list(dict.fromkeys(doctor_ids))
        stmt = select(DoctorORM).where(
            and_(
                DoctorORM.id.in_(unique_ids),
                DoctorORM.publication_status == PublicationStatus.ACTIVE.value,
                DoctorORM.merged_into_doctor_id.is_(None),
            )
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        by_id = {p.id: p for p in await self._hydrate_doctors(rows, now=ref_now)}
        return [by_id[did] for did in unique_ids if did in by_id]

    async def _run_search_pass(
        self,
        *,
        filters: DoctorSearchFilters,
        resolved_specialty_ids: set[UUID],
        radius_km: float | None,
        apply_district_filter: bool,
        now: datetime,
    ) -> tuple[list[DoctorORM], dict[UUID, float]]:
        stmt = select(DoctorORM).where(
            and_(
                DoctorORM.publication_status == PublicationStatus.ACTIVE.value,
                DoctorORM.merged_into_doctor_id.is_(None),
            )
        )

        if filters.query and filters.query.strip():
            q_norm = normalize_name(filters.query)
            q_like = f"%{filters.query.strip()}%"
            stmt = stmt.where(
                or_(
                    DoctorORM.canonical_name.ilike(q_like),
                    DoctorORM.normalized_name.ilike(f"%{q_norm}%"),
                    func.similarity(DoctorORM.normalized_name, q_norm) > 0.25,
                )
            )

        if resolved_specialty_ids:
            spec_exists = (
                select(DoctorSpecialtyORM.doctor_id)
                .where(
                    and_(
                        DoctorSpecialtyORM.doctor_id == DoctorORM.id,
                        DoctorSpecialtyORM.specialty_id.in_(resolved_specialty_ids),
                    )
                )
                .exists()
            )
            stmt = stmt.where(spec_exists)

        has_geo = filters.latitude is not None and filters.longitude is not None
        distance_by_hospital_id: dict[UUID, float] = {}
        if has_geo:
            assert filters.latitude is not None and filters.longitude is not None
            point = _geog_point_expr(filters.latitude, filters.longitude)
            dist_stmt = select(
                HospitalORM.id,
                (func.ST_Distance(HospitalORM.location, point) / 1000.0).label("dist_km"),
            ).where(
                and_(
                    HospitalORM.is_active.is_(True),
                    HospitalORM.location.is_not(None),
                )
            )
            for h_id, dist_km in (await self._session.execute(dist_stmt)).all():
                if dist_km is not None:
                    distance_by_hospital_id[h_id] = float(dist_km)

        needs_hospital_join = any(
            [
                has_geo and radius_km is not None,
                apply_district_filter and bool(filters.district),
                bool(filters.city),
                filters.hospital_id is not None,
                filters.day_of_week is not None,
            ]
        )
        if needs_hospital_join:
            aff_conditions: list[Any] = [
                DoctorHospitalORM.doctor_id == DoctorORM.id,
                DoctorHospitalORM.is_active.is_(True),
                HospitalORM.is_active.is_(True),
            ]
            if has_geo and radius_km is not None:
                assert filters.latitude is not None and filters.longitude is not None
                point = _geog_point_expr(filters.latitude, filters.longitude)
                aff_conditions.append(HospitalORM.location.is_not(None))
                aff_conditions.append(
                    func.ST_DWithin(HospitalORM.location, point, radius_km * 1000.0)
                )
            if apply_district_filter and filters.district:
                aff_conditions.append(
                    func.lower(HospitalORM.district) == filters.district.strip().lower()
                )
            if filters.city:
                aff_conditions.append(func.lower(HospitalORM.city) == filters.city.strip().lower())
            if filters.hospital_id is not None:
                aff_conditions.append(HospitalORM.id == filters.hospital_id)

            aff_sub = (
                select(DoctorHospitalORM.id)
                .join(HospitalORM, HospitalORM.id == DoctorHospitalORM.hospital_id)
                .where(and_(*aff_conditions))
            )

            if filters.day_of_week is not None:
                cutoff = now - STALE_SCHEDULE_MAX_AGE
                sched_exists = (
                    select(PublishedScheduleORM.id)
                    .where(
                        and_(
                            PublishedScheduleORM.doctor_hospital_id == DoctorHospitalORM.id,
                            PublishedScheduleORM.is_active.is_(True),
                            PublishedScheduleORM.day_of_week == filters.day_of_week,
                            PublishedScheduleORM.last_observed_at >= cutoff,
                        )
                    )
                    .exists()
                )
                aff_sub = aff_sub.where(sched_exists)

            stmt = stmt.where(aff_sub.exists())

        rows = list((await self._session.execute(stmt)).scalars().all())
        return rows, distance_by_hospital_id

    async def search_doctors(
        self,
        filters: DoctorSearchFilters,
        *,
        now: datetime | None = None,
    ) -> DoctorSearchResult:
        ref_now = now or datetime.now(UTC)

        resolved_specialty_ids: set[UUID] = set()
        if filters.specialty_codes:
            resolved_map = await self.resolve_specialty_codes(filters.specialty_codes)
            if not resolved_map:
                return DoctorSearchResult(
                    items=(),
                    total=0,
                    applied_radius_km=filters.radius_km if filters.latitude is not None else None,
                    used_district_fallback=False,
                )
            resolved_specialty_ids = {spec.id for spec in resolved_map.values()}

        has_geo = filters.latitude is not None and filters.longitude is not None
        applied_radius_km: float | None = filters.radius_km if has_geo else None
        used_district_fallback = False

        def _filter_verified(rows: Sequence[DoctorORM]) -> list[DoctorORM]:
            if not filters.verified_only:
                return list(rows)
            return [
                r
                for r in rows
                if effective_verification_status(
                    VerificationStatus(r.verification_status),
                    r.verification_expires_at,
                    ref_now,
                )
                in (VerificationStatus.SPECIALIST_VERIFIED, VerificationStatus.GENERAL_VERIFIED)
            ]

        if has_geo:
            rows, distance_map = await self._run_search_pass(
                filters=filters,
                resolved_specialty_ids=resolved_specialty_ids,
                radius_km=filters.radius_km,
                apply_district_filter=False,
                now=ref_now,
            )
            rows = _filter_verified(rows)

            if len(rows) < AUTO_EXPAND_MIN_RESULTS and filters.radius_km < AUTO_EXPAND_RADIUS_KM:
                expanded_rows, distance_map = await self._run_search_pass(
                    filters=filters,
                    resolved_specialty_ids=resolved_specialty_ids,
                    radius_km=AUTO_EXPAND_RADIUS_KM,
                    apply_district_filter=False,
                    now=ref_now,
                )
                expanded_rows = _filter_verified(expanded_rows)
                if len(expanded_rows) > len(rows):
                    rows = expanded_rows
                    applied_radius_km = AUTO_EXPAND_RADIUS_KM

            if len(rows) < AUTO_EXPAND_MIN_RESULTS and filters.district:
                fallback_rows, distance_map = await self._run_search_pass(
                    filters=filters,
                    resolved_specialty_ids=resolved_specialty_ids,
                    radius_km=None,
                    apply_district_filter=True,
                    now=ref_now,
                )
                fallback_rows = _filter_verified(fallback_rows)
                if len(fallback_rows) > len(rows):
                    rows = fallback_rows
                    applied_radius_km = None
                    used_district_fallback = True
        else:
            rows, distance_map = await self._run_search_pass(
                filters=filters,
                resolved_specialty_ids=resolved_specialty_ids,
                radius_km=None,
                apply_district_filter=True,
                now=ref_now,
            )
            rows = _filter_verified(rows)

        profiles = await self._hydrate_doctors(
            rows,
            now=ref_now,
            distance_by_hospital_id=distance_map if has_geo else None,
        )

        district_norm = filters.district.strip().lower() if filters.district else None
        city_norm = filters.city.strip().lower() if filters.city else None

        hits: list[DoctorSearchHit] = []
        for profile in profiles:
            matched_primary = (
                any(
                    link.is_primary and link.specialty.id in resolved_specialty_ids
                    for link in profile.specialties
                )
                if resolved_specialty_ids
                else any(link.is_primary for link in profile.specialties)
            )

            distances = [
                aff.distance_km for aff in profile.affiliations if aff.distance_km is not None
            ]
            nearest_distance_km = min(distances) if distances else None

            visible_freshnesses = [
                s.freshness for aff in profile.affiliations for s in aff.schedules
            ]
            if ScheduleFreshness.FRESH in visible_freshnesses:
                best_freshness: ScheduleFreshness | None = ScheduleFreshness.FRESH
            elif ScheduleFreshness.STALE in visible_freshnesses:
                best_freshness = ScheduleFreshness.STALE
            else:
                best_freshness = None

            hits.append(
                DoctorSearchHit(
                    doctor=profile,
                    nearest_distance_km=nearest_distance_km,
                    matched_primary_specialty=matched_primary,
                    best_schedule_freshness=best_freshness,
                )
            )

        def _location_sort_key(hit: DoctorSearchHit) -> tuple[int, float]:
            if has_geo:
                if hit.nearest_distance_km is not None:
                    return (0, hit.nearest_distance_km)
                return (1, float("inf"))
            if city_norm or district_norm:
                exact_city = bool(
                    city_norm
                    and any(
                        (aff.hospital.city or "").strip().lower() == city_norm
                        for aff in hit.doctor.affiliations
                    )
                )
                exact_district = bool(
                    district_norm
                    and any(
                        (aff.hospital.district or "").strip().lower() == district_norm
                        for aff in hit.doctor.affiliations
                    )
                )
                if exact_city:
                    return (0, 0.0)
                if exact_district:
                    return (1, 0.0)
                return (2, 0.0)
            return (0, 0.0)

        hits.sort(
            key=lambda hit: (
                verification_rank(hit.doctor.effective_verification_status),
                0 if hit.matched_primary_specialty else 1,
                _location_sort_key(hit),
                freshness_rank(hit.best_schedule_freshness),
                hit.doctor.canonical_name.lower(),
                str(hit.doctor.id),
            )
        )

        total = len(hits)
        sliced = tuple(hits[filters.offset : filters.offset + filters.limit])
        return DoctorSearchResult(
            items=sliced,
            total=total,
            applied_radius_km=applied_radius_km,
            used_district_fallback=used_district_fallback,
        )

    # ------------------------------------------------------------------
    # Admin CRUD Mutations
    # ------------------------------------------------------------------

    async def _resolve_required_specialties(
        self, specialty_codes: Sequence[tuple[str, bool]]
    ) -> dict[str, SpecialtyORM]:
        if not specialty_codes:
            return {}
        codes = [code.strip().lower() for code, _ in specialty_codes]
        rows = (
            (await self._session.execute(select(SpecialtyORM).where(SpecialtyORM.code.in_(codes))))
            .scalars()
            .all()
        )
        spec_map = {r.code: r for r in rows}
        missing = [c for c in codes if c not in spec_map]
        if missing:
            raise SpecialtyNotFoundError(f"Unknown specialty codes: {', '.join(missing)}")
        return spec_map

    async def create_doctor(
        self,
        *,
        canonical_name: str,
        title: str | None,
        qualifications_text: str | None,
        photo_url: str | None,
        slmc_number: str | None,
        slmc_register_type: SlmcRegisterType | None,
        verification_status: VerificationStatus,
        publication_status: PublicationStatus,
        specialty_codes: Sequence[tuple[str, bool]],
        actor_user_id: UUID | None,
        reason: str,
        doctor_id: UUID | None = None,
    ) -> DoctorProfile:
        if verification_status != VerificationStatus.UNVERIFIED_SOURCED:
            raise InvalidCatalogStateError(
                "New doctors must start as unverified_sourced; use the verify workflow to verify"
            )
        if publication_status == PublicationStatus.SUPPRESSED_OPT_OUT:
            raise InvalidCatalogStateError(
                "Use the PDPA suppress-opt-out workflow to suppress a doctor"
            )

        norm_name = normalize_name(canonical_name)
        tombstone_candidate = compute_suppression_tombstone_hash(canonical_name, slmc_number)
        suppressed = await self._session.scalar(
            select(DoctorORM.id).where(DoctorORM.suppression_tombstone_hash == tombstone_candidate)
        )
        if suppressed is not None:
            raise InvalidCatalogStateError(
                "Doctor matches a PDPA opt-out suppression tombstone and cannot be created"
            )

        spec_map = await self._resolve_required_specialties(specialty_codes)

        row = DoctorORM(
            id=doctor_id or uuid4(),
            canonical_name=canonical_name.strip(),
            normalized_name=norm_name,
            title=title,
            qualifications_text=qualifications_text,
            photo_url=photo_url,
            slmc_number=slmc_number.strip() if slmc_number else None,
            slmc_register_type=slmc_register_type.value if slmc_register_type else None,
            verification_status=verification_status.value,
            publication_status=publication_status.value,
        )
        self._session.add(row)
        try:
            await self._session.flush()
        except IntegrityError as exc:
            await self._session.rollback()
            raise DuplicateCatalogRecordError(
                "Doctor with duplicate SLMC number already exists"
            ) from exc

        for code, is_primary in specialty_codes:
            spec = spec_map[code.strip().lower()]
            self._session.add(
                DoctorSpecialtyORM(
                    doctor_id=row.id,
                    specialty_id=spec.id,
                    is_primary=is_primary,
                )
            )

        await self._record_revision(
            entity_type=CatalogEntityType.DOCTOR,
            entity_id=row.id,
            action=CatalogRevisionAction.CREATE,
            before_snapshot=None,
            after_snapshot=_doctor_snapshot(row),
            actor_user_id=actor_user_id,
            reason=reason,
        )
        await self._session.commit()
        profile = await self.get_doctor_by_id(row.id, include_inactive=True)
        assert profile is not None
        return profile

    async def update_doctor(
        self,
        doctor_id: UUID,
        *,
        updates: dict[str, Any],
        specialty_codes: Sequence[tuple[str, bool]] | None,
        actor_user_id: UUID | None,
        reason: str,
    ) -> DoctorProfile:
        row = await self._session.get(DoctorORM, doctor_id)
        if row is None:
            raise DoctorNotFoundError(f"Doctor '{doctor_id}' not found")
        if row.publication_status == PublicationStatus.SUPPRESSED_OPT_OUT.value:
            raise InvalidCatalogStateError("Cannot modify a PDPA-suppressed doctor record")

        before = _doctor_snapshot(row)
        if "canonical_name" in updates and updates["canonical_name"] is not None:
            row.canonical_name = str(updates.pop("canonical_name")).strip()
            row.normalized_name = normalize_name(row.canonical_name)

        for field_name, val in updates.items():
            if field_name == "publication_status" and val is not None:
                status_val = val.value if hasattr(val, "value") else str(val)
                if status_val == PublicationStatus.SUPPRESSED_OPT_OUT.value:
                    raise InvalidCatalogStateError(
                        "Use the PDPA suppress-opt-out workflow to suppress a doctor"
                    )
                row.publication_status = status_val
            elif field_name == "slmc_register_type" and val is not None:
                row.slmc_register_type = val.value if hasattr(val, "value") else str(val)
            elif hasattr(row, field_name):
                setattr(row, field_name, val)

        if specialty_codes is not None:
            spec_map = await self._resolve_required_specialties(specialty_codes)
            await self._session.execute(
                delete(DoctorSpecialtyORM).where(DoctorSpecialtyORM.doctor_id == row.id)
            )
            for code, is_primary in specialty_codes:
                self._session.add(
                    DoctorSpecialtyORM(
                        doctor_id=row.id,
                        specialty_id=spec_map[code.strip().lower()].id,
                        is_primary=is_primary,
                    )
                )

        try:
            await self._session.flush()
        except IntegrityError as exc:
            await self._session.rollback()
            raise DuplicateCatalogRecordError("Doctor update violates a unique constraint") from exc

        await self._record_revision(
            entity_type=CatalogEntityType.DOCTOR,
            entity_id=row.id,
            action=CatalogRevisionAction.UPDATE,
            before_snapshot=before,
            after_snapshot=_doctor_snapshot(row),
            actor_user_id=actor_user_id,
            reason=reason,
        )
        await self._session.commit()
        profile = await self.get_doctor_by_id(row.id, include_inactive=True)
        assert profile is not None
        return profile

    async def verify_doctor(
        self,
        doctor_id: UUID,
        *,
        slmc_number: str,
        slmc_register_type: SlmcRegisterType,
        verification_method: VerificationMethod,
        actor_user_id: UUID | None,
        reason: str,
        verified_at: datetime | None = None,
        verification_expires_at: datetime | None = None,
    ) -> DoctorProfile:
        row = await self._session.get(DoctorORM, doctor_id)
        if row is None:
            raise DoctorNotFoundError(f"Doctor '{doctor_id}' not found")
        if row.publication_status == PublicationStatus.SUPPRESSED_OPT_OUT.value:
            raise InvalidCatalogStateError("Cannot verify a PDPA-suppressed doctor")

        before = _doctor_snapshot(row)
        ts = verified_at or datetime.now(UTC)
        row.slmc_number = slmc_number.strip()
        row.slmc_register_type = slmc_register_type.value
        row.verification_status = (
            VerificationStatus.SPECIALIST_VERIFIED.value
            if slmc_register_type == SlmcRegisterType.SPECIALIST
            else VerificationStatus.GENERAL_VERIFIED.value
        )
        row.verified_at = ts
        row.verified_by_user_id = actor_user_id
        row.verification_method = verification_method.value
        row.verification_expires_at = verification_expires_at or (ts + DEFAULT_VERIFICATION_TTL)

        try:
            await self._session.flush()
        except IntegrityError as exc:
            await self._session.rollback()
            raise DuplicateCatalogRecordError(
                f"SLMC number '{slmc_number}' is already assigned to another doctor"
            ) from exc

        await self._record_revision(
            entity_type=CatalogEntityType.DOCTOR,
            entity_id=row.id,
            action=CatalogRevisionAction.VERIFY,
            before_snapshot=before,
            after_snapshot=_doctor_snapshot(row),
            actor_user_id=actor_user_id,
            reason=reason,
        )
        await self._session.commit()
        profile = await self.get_doctor_by_id(row.id, include_inactive=True)
        assert profile is not None
        return profile

    async def suppress_doctor_opt_out(
        self,
        doctor_id: UUID,
        *,
        actor_user_id: UUID | None,
        reason: str,
    ) -> DoctorProfile:
        row = await self._session.get(DoctorORM, doctor_id)
        if row is None:
            raise DoctorNotFoundError(f"Doctor '{doctor_id}' not found")

        before = _doctor_snapshot(row)
        now = datetime.now(UTC)
        tombstone = compute_suppression_tombstone_hash(row.canonical_name, row.slmc_number)
        short_id = str(row.id)[:8]

        row.publication_status = PublicationStatus.SUPPRESSED_OPT_OUT.value
        row.suppression_tombstone_hash = tombstone
        row.suppressed_at = now
        row.canonical_name = f"Suppressed Doctor ({short_id})"
        row.normalized_name = f"suppressed {short_id}"
        row.title = None
        row.qualifications_text = None
        row.photo_url = None
        row.slmc_number = None

        aff_ids = list(
            (
                await self._session.execute(
                    select(DoctorHospitalORM.id).where(DoctorHospitalORM.doctor_id == row.id)
                )
            )
            .scalars()
            .all()
        )
        if aff_ids:
            await self._session.execute(
                update(DoctorHospitalORM)
                .where(DoctorHospitalORM.id.in_(aff_ids))
                .values(is_active=False)
            )
            await self._session.execute(
                update(PublishedScheduleORM)
                .where(PublishedScheduleORM.doctor_hospital_id.in_(aff_ids))
                .values(is_active=False)
            )

        await self._record_revision(
            entity_type=CatalogEntityType.DOCTOR,
            entity_id=row.id,
            action=CatalogRevisionAction.SUPPRESS_OPT_OUT,
            before_snapshot=before,
            after_snapshot={
                "id": str(row.id),
                "publication_status": row.publication_status,
                "suppression_tombstone_hash": tombstone,
                "suppressed_at": now.isoformat(),
            },
            actor_user_id=actor_user_id,
            reason=reason,
        )
        await self._session.commit()
        profile = await self.get_doctor_by_id(row.id, include_inactive=True)
        assert profile is not None
        return profile

    async def merge_doctor(
        self,
        duplicate_doctor_id: UUID,
        *,
        surviving_doctor_id: UUID,
        actor_user_id: UUID | None,
        reason: str,
    ) -> DoctorProfile:
        if duplicate_doctor_id == surviving_doctor_id:
            raise InvalidCatalogStateError("Cannot merge a doctor into itself")

        dup = await self._session.get(DoctorORM, duplicate_doctor_id)
        target = await self._session.get(DoctorORM, surviving_doctor_id)
        if dup is None:
            raise DoctorNotFoundError(f"Doctor '{duplicate_doctor_id}' not found")
        if target is None:
            raise DoctorNotFoundError(f"Surviving doctor '{surviving_doctor_id}' not found")

        before = _doctor_snapshot(dup)
        dup.merged_into_doctor_id = target.id
        dup.publication_status = PublicationStatus.HIDDEN.value

        await self._session.execute(
            update(DoctorSourceLinkORM)
            .where(DoctorSourceLinkORM.doctor_id == dup.id)
            .values(doctor_id=target.id)
        )

        # Reassign hospital affiliations and their published schedules
        target_affs_by_hospital = {
            aff.hospital_id: aff.id
            for aff in (
                await self._session.execute(
                    select(DoctorHospitalORM).where(DoctorHospitalORM.doctor_id == target.id)
                )
            )
            .scalars()
            .all()
        }
        dup_affs = (
            (
                await self._session.execute(
                    select(DoctorHospitalORM).where(DoctorHospitalORM.doctor_id == dup.id)
                )
            )
            .scalars()
            .all()
        )
        for aff in dup_affs:
            target_aff_id = target_affs_by_hospital.get(aff.hospital_id)
            if target_aff_id is None:
                aff.doctor_id = target.id
                target_affs_by_hospital[aff.hospital_id] = aff.id
            else:
                await self._session.execute(
                    update(PublishedScheduleORM)
                    .where(PublishedScheduleORM.doctor_hospital_id == aff.id)
                    .values(doctor_hospital_id=target_aff_id)
                )
                aff.is_active = False

        await self._record_revision(
            entity_type=CatalogEntityType.DOCTOR,
            entity_id=dup.id,
            action=CatalogRevisionAction.MERGE,
            before_snapshot=before,
            after_snapshot=_doctor_snapshot(dup),
            actor_user_id=actor_user_id,
            reason=reason,
        )
        await self._session.commit()
        profile = await self.get_doctor_by_id(target.id, include_inactive=True)
        assert profile is not None
        return profile

    async def upsert_doctor_hospital(
        self,
        *,
        doctor_id: UUID,
        hospital_id: UUID,
        booking_url: str | None,
        consultation_notes: str | None,
        source_id: UUID | None,
        source_label: str | None,
        source_url: str | None,
        last_observed_at: datetime | None,
        is_active: bool,
        actor_user_id: UUID | None,
        reason: str,
    ) -> DoctorHospitalAffiliation:
        doc = await self._session.get(DoctorORM, doctor_id)
        if doc is None:
            raise DoctorNotFoundError(f"Doctor '{doctor_id}' not found")
        hosp = await self.get_hospital_by_id(hospital_id)
        if hosp is None:
            raise HospitalNotFoundError(f"Hospital '{hospital_id}' not found")

        existing = await self._session.scalar(
            select(DoctorHospitalORM).where(
                and_(
                    DoctorHospitalORM.doctor_id == doctor_id,
                    DoctorHospitalORM.hospital_id == hospital_id,
                )
            )
        )
        ts = last_observed_at or datetime.now(UTC)
        if existing is None:
            row = DoctorHospitalORM(
                id=uuid4(),
                doctor_id=doctor_id,
                hospital_id=hospital_id,
                booking_url=booking_url,
                consultation_notes=consultation_notes,
                source_id=source_id,
                source_label=source_label,
                source_url=source_url,
                last_observed_at=ts,
                is_active=is_active,
            )
            self._session.add(row)
            action = CatalogRevisionAction.CREATE
            before_snap = None
        else:
            row = existing
            action = CatalogRevisionAction.UPDATE
            before_snap = {
                "booking_url": row.booking_url,
                "consultation_notes": row.consultation_notes,
                "source_label": row.source_label,
                "source_url": row.source_url,
                "last_observed_at": row.last_observed_at.isoformat(),
                "is_active": row.is_active,
            }
            row.booking_url = booking_url
            row.consultation_notes = consultation_notes
            row.source_id = source_id
            row.source_label = source_label
            row.source_url = source_url
            row.last_observed_at = ts
            row.is_active = is_active

        await self._session.flush()
        await self._record_revision(
            entity_type=CatalogEntityType.DOCTOR_HOSPITAL,
            entity_id=row.id,
            action=action,
            before_snapshot=before_snap,
            after_snapshot={
                "doctor_id": str(row.doctor_id),
                "hospital_id": str(row.hospital_id),
                "booking_url": row.booking_url,
                "source_label": row.source_label,
                "last_observed_at": row.last_observed_at.isoformat(),
                "is_active": row.is_active,
            },
            actor_user_id=actor_user_id,
            reason=reason,
        )
        await self._session.commit()
        return DoctorHospitalAffiliation(
            id=row.id,
            doctor_id=row.doctor_id,
            hospital=hosp,
            booking_url=row.booking_url or hosp.default_booking_url,
            consultation_notes=row.consultation_notes,
            source_id=row.source_id,
            source_label=row.source_label or hosp.name_i18n.get("en"),
            source_url=row.source_url,
            last_observed_at=row.last_observed_at,
            is_active=row.is_active,
            schedules=(),
            schedule_notice="Check hospital for current schedule",
        )

    async def create_published_schedule(
        self,
        *,
        doctor_hospital_id: UUID,
        day_of_week: int,
        start_time: time,
        end_time: time | None,
        fee_min_lkr: int | None,
        fee_max_lkr: int | None,
        booking_url: str | None,
        source_id: UUID | None,
        source_url: str | None,
        last_observed_at: datetime | None,
        actor_user_id: UUID | None,
        reason: str,
    ) -> PublishedSchedule:
        aff = await self._session.get(DoctorHospitalORM, doctor_hospital_id)
        if aff is None:
            raise AffiliationNotFoundError(
                f"Doctor-hospital affiliation '{doctor_hospital_id}' not found"
            )
        if not (0 <= day_of_week <= 6):
            raise InvalidCatalogStateError("day_of_week must be between 0 (Monday) and 6 (Sunday)")

        ts = last_observed_at or datetime.now(UTC)
        row = PublishedScheduleORM(
            id=uuid4(),
            doctor_hospital_id=doctor_hospital_id,
            day_of_week=day_of_week,
            start_time=start_time,
            end_time=end_time,
            fee_min_lkr=fee_min_lkr,
            fee_max_lkr=fee_max_lkr,
            booking_url=booking_url,
            source_id=source_id,
            source_url=source_url,
            last_observed_at=ts,
            is_active=True,
        )
        self._session.add(row)
        await self._session.flush()
        await self._record_revision(
            entity_type=CatalogEntityType.PUBLISHED_SCHEDULE,
            entity_id=row.id,
            action=CatalogRevisionAction.CREATE,
            before_snapshot=None,
            after_snapshot=_schedule_snapshot(row),
            actor_user_id=actor_user_id,
            reason=reason,
        )
        await self._session.commit()
        return _to_schedule(row, now=datetime.now(UTC))

    async def update_published_schedule(
        self,
        schedule_id: UUID,
        *,
        updates: dict[str, Any],
        actor_user_id: UUID | None,
        reason: str,
    ) -> PublishedSchedule:
        row = await self._session.get(PublishedScheduleORM, schedule_id)
        if row is None:
            raise ScheduleNotFoundError(f"Published schedule '{schedule_id}' not found")

        before = _schedule_snapshot(row)
        for field_name, val in updates.items():
            if hasattr(row, field_name):
                setattr(row, field_name, val)

        if not (0 <= row.day_of_week <= 6):
            raise InvalidCatalogStateError("day_of_week must be between 0 (Monday) and 6 (Sunday)")

        await self._session.flush()
        await self._record_revision(
            entity_type=CatalogEntityType.PUBLISHED_SCHEDULE,
            entity_id=row.id,
            action=CatalogRevisionAction.UPDATE,
            before_snapshot=before,
            after_snapshot=_schedule_snapshot(row),
            actor_user_id=actor_user_id,
            reason=reason,
        )
        await self._session.commit()
        return _to_schedule(row, now=datetime.now(UTC))

    async def list_revisions(
        self,
        *,
        entity_type: CatalogEntityType | None = None,
        entity_id: UUID | None = None,
        limit: int = 50,
    ) -> list[CatalogRevision]:
        stmt = (
            select(CatalogRevisionORM).order_by(CatalogRevisionORM.created_at.desc()).limit(limit)
        )
        if entity_type is not None:
            stmt = stmt.where(CatalogRevisionORM.entity_type == entity_type.value)
        if entity_id is not None:
            stmt = stmt.where(CatalogRevisionORM.entity_id == entity_id)
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_to_revision(row) for row in rows]

    # ------------------------------------------------------------------
    # Ingestion reconciliation & staging support (ADR-0004)
    # ------------------------------------------------------------------

    async def is_doctor_suppressed_opt_out(
        self,
        *,
        canonical_name: str,
        slmc_number: str | None = None,
    ) -> bool:
        tombstone = compute_suppression_tombstone_hash(canonical_name, slmc_number)
        conditions = [DoctorORM.suppression_tombstone_hash == tombstone]
        if slmc_number and slmc_number.strip():
            conditions.append(
                and_(
                    DoctorORM.slmc_number == slmc_number.strip(),
                    DoctorORM.publication_status == PublicationStatus.SUPPRESSED_OPT_OUT.value,
                )
            )
        found = await self._session.scalar(select(DoctorORM.id).where(or_(*conditions)).limit(1))
        return found is not None

    async def _resolve_surviving_doctor_id(self, doctor_id: UUID) -> UUID:
        current_id = doctor_id
        seen: set[UUID] = set()
        while current_id not in seen:
            seen.add(current_id)
            merged_into = await self._session.scalar(
                select(DoctorORM.merged_into_doctor_id).where(DoctorORM.id == current_id)
            )
            if merged_into is None:
                return current_id
            current_id = merged_into
        return current_id

    async def match_doctor_for_ingestion(
        self,
        *,
        source_id: UUID,
        external_source_key: str,
        canonical_name: str,
        slmc_number: str | None = None,
        trgm_threshold: float = 0.45,
    ) -> DoctorIngestionMatch:
        # Step 1: Exact SLMC number
        if slmc_number and slmc_number.strip():
            slmc_doc_id = await self._session.scalar(
                select(DoctorORM.id).where(DoctorORM.slmc_number == slmc_number.strip())
            )
            if slmc_doc_id is not None:
                surviving_id = await self._resolve_surviving_doctor_id(slmc_doc_id)
                profile = await self.get_doctor_by_id(surviving_id, include_inactive=True)
                if profile is not None:
                    return DoctorIngestionMatch(
                        matched_doctor=profile,
                        match_method="slmc_number",
                    )

        # Step 2: Exact (source_id, external_source_key) link
        linked_doc_id = await self._session.scalar(
            select(DoctorSourceLinkORM.doctor_id).where(
                and_(
                    DoctorSourceLinkORM.source_id == source_id,
                    DoctorSourceLinkORM.external_source_key == external_source_key,
                )
            )
        )
        if linked_doc_id is not None:
            surviving_id = await self._resolve_surviving_doctor_id(linked_doc_id)
            profile = await self.get_doctor_by_id(surviving_id, include_inactive=True)
            if profile is not None:
                return DoctorIngestionMatch(
                    matched_doctor=profile,
                    match_method="source_key",
                )

        # Step 3: pg_trgm fuzzy name similarity
        norm_name = normalize_name(canonical_name)
        if not norm_name:
            return DoctorIngestionMatch(matched_doctor=None, match_method=None)

        sim_expr = func.similarity(DoctorORM.normalized_name, norm_name)
        trgm_rows = (
            await self._session.execute(
                select(DoctorORM.id, DoctorORM.canonical_name, sim_expr.label("sim"))
                .where(
                    and_(
                        DoctorORM.publication_status != PublicationStatus.SUPPRESSED_OPT_OUT.value,
                        DoctorORM.merged_into_doctor_id.is_(None),
                        sim_expr >= trgm_threshold,
                    )
                )
                .order_by(sim_expr.desc())
                .limit(5)
            )
        ).all()

        if trgm_rows:
            candidates = tuple(
                DoctorDuplicateCandidate(
                    doctor_id=row.id,
                    canonical_name=row.canonical_name,
                    similarity=round(float(row.sim), 4),
                )
                for row in trgm_rows
            )
            return DoctorIngestionMatch(
                matched_doctor=None,
                match_method="pg_trgm",
                candidates=candidates,
            )

        return DoctorIngestionMatch(matched_doctor=None, match_method=None)

    async def find_hospital_for_ingestion(
        self,
        *,
        hospital_name: str,
        branch_name: str | None = None,
    ) -> Hospital | None:
        hospitals = await self.list_hospitals(active_only=False)
        target_name = normalize_alias(hospital_name)
        target_branch = normalize_alias(branch_name) if branch_name else None
        for hospital in hospitals:
            en_name = normalize_alias(hospital.name_i18n.get("en") or "")
            hosp_branch = normalize_alias(hospital.branch_name) if hospital.branch_name else None
            if en_name == target_name and (target_branch is None or hosp_branch == target_branch):
                return hospital
        if target_branch is not None:
            for hospital in hospitals:
                en_name = normalize_alias(hospital.name_i18n.get("en") or "")
                if en_name == target_name:
                    return hospital
        return None

    async def upsert_doctor_source_link(
        self,
        *,
        source_id: UUID,
        external_source_key: str,
        doctor_id: UUID,
    ) -> None:
        existing = await self._session.scalar(
            select(DoctorSourceLinkORM).where(
                and_(
                    DoctorSourceLinkORM.source_id == source_id,
                    DoctorSourceLinkORM.external_source_key == external_source_key,
                )
            )
        )
        if existing is None:
            self._session.add(
                DoctorSourceLinkORM(
                    id=uuid4(),
                    source_id=source_id,
                    external_source_key=external_source_key,
                    doctor_id=doctor_id,
                )
            )
        else:
            existing.doctor_id = doctor_id
        await self._session.flush()

    async def touch_doctor_observation_heartbeat(
        self,
        *,
        doctor_id: UUID,
        source_id: UUID,
        hospital_name: str | None,
        observed_at: datetime,
    ) -> int:
        conditions = [
            DoctorHospitalORM.doctor_id == doctor_id,
            DoctorHospitalORM.is_active.is_(True),
        ]
        if hospital_name:
            hosp = await self.find_hospital_for_ingestion(hospital_name=hospital_name)
            if hosp is not None:
                conditions.append(
                    or_(
                        DoctorHospitalORM.source_id == source_id,
                        DoctorHospitalORM.hospital_id == hosp.id,
                    )
                )
            else:
                conditions.append(DoctorHospitalORM.source_id == source_id)
        else:
            conditions.append(DoctorHospitalORM.source_id == source_id)

        result = await self._session.execute(
            update(DoctorHospitalORM)
            .where(and_(*conditions))
            .values(last_observed_at=observed_at, updated_at=observed_at)
        )
        await self._session.commit()
        return int(getattr(result, "rowcount", 0) or 0)

    async def apply_approved_doctor_staged_change(
        self,
        *,
        actor_user_id: UUID,
        source_id: UUID,
        source_label: str,
        external_source_key: str,
        source_url: str,
        matched_doctor_id: UUID | None,
        canonical_name: str,
        title: str | None,
        qualifications_text: str | None,
        photo_url: str | None,
        slmc_number: str | None,
        specialty_codes: Sequence[str],
        hospital_name: str | None,
        branch_name: str | None,
        booking_url: str | None,
        observed_at: datetime,
        reason: str,
    ) -> DoctorProfile:
        spec_pairs = [(code, idx == 0) for idx, code in enumerate(specialty_codes)]
        if matched_doctor_id is None:
            doctor = await self.create_doctor(
                canonical_name=canonical_name,
                title=title,
                qualifications_text=qualifications_text,
                photo_url=photo_url,
                slmc_number=slmc_number,
                slmc_register_type=None,
                verification_status=VerificationStatus.UNVERIFIED_SOURCED,
                publication_status=PublicationStatus.ACTIVE,
                specialty_codes=spec_pairs,
                actor_user_id=actor_user_id,
                reason=reason,
            )
        else:
            updates: dict[str, Any] = {}
            if canonical_name and canonical_name.strip():
                updates["canonical_name"] = canonical_name
            if title is not None:
                updates["title"] = title
            if qualifications_text is not None:
                updates["qualifications_text"] = qualifications_text
            if photo_url is not None:
                updates["photo_url"] = photo_url
            if slmc_number:
                updates["slmc_number"] = slmc_number
            doctor = await self.update_doctor(
                matched_doctor_id,
                updates=updates,
                specialty_codes=spec_pairs if spec_pairs else None,
                actor_user_id=actor_user_id,
                reason=reason,
            )

        await self.upsert_doctor_source_link(
            source_id=source_id,
            external_source_key=external_source_key,
            doctor_id=doctor.id,
        )
        await self._session.commit()

        await self._upsert_hospital_affiliation_if_matched(
            doctor_id=doctor.id,
            hospital_name=hospital_name,
            branch_name=branch_name,
            booking_url=booking_url,
            source_id=source_id,
            source_label=source_label,
            source_url=source_url,
            observed_at=observed_at,
            actor_user_id=actor_user_id,
            reason=reason,
        )

        hydrated = await self.get_doctor_by_id(doctor.id, include_inactive=True)
        assert hydrated is not None
        return hydrated

    async def _upsert_hospital_affiliation_if_matched(
        self,
        *,
        doctor_id: UUID,
        hospital_name: str | None,
        branch_name: str | None,
        booking_url: str | None,
        source_id: UUID,
        source_label: str,
        source_url: str,
        observed_at: datetime,
        actor_user_id: UUID,
        reason: str,
    ) -> None:
        if not hospital_name:
            return
        hosp = await self.find_hospital_for_ingestion(
            hospital_name=hospital_name, branch_name=branch_name
        )
        if hosp is not None:
            await self.upsert_doctor_hospital(
                doctor_id=doctor_id,
                hospital_id=hosp.id,
                booking_url=booking_url,
                consultation_notes=None,
                source_id=source_id,
                source_label=source_label,
                source_url=source_url,
                last_observed_at=observed_at,
                is_active=True,
                actor_user_id=actor_user_id,
                reason=reason,
            )

    async def apply_merged_doctor_staged_change(
        self,
        *,
        actor_user_id: UUID,
        target_doctor_id: UUID,
        source_id: UUID,
        source_label: str,
        external_source_key: str,
        source_url: str,
        title: str | None,
        qualifications_text: str | None,
        photo_url: str | None,
        slmc_number: str | None,
        specialty_codes: Sequence[str],
        hospital_name: str | None,
        branch_name: str | None,
        booking_url: str | None,
        observed_at: datetime,
        reason: str,
    ) -> DoctorProfile:
        surviving_id = await self._resolve_surviving_doctor_id(target_doctor_id)
        row = await self._session.get(DoctorORM, surviving_id)
        if row is None:
            raise DoctorNotFoundError(f"Doctor '{target_doctor_id}' not found")
        if row.publication_status == PublicationStatus.SUPPRESSED_OPT_OUT.value:
            raise InvalidCatalogStateError("Cannot merge into a PDPA-suppressed doctor record")

        before = _doctor_snapshot(row)
        if not row.title and title:
            row.title = title
        if not row.qualifications_text and qualifications_text:
            row.qualifications_text = qualifications_text
        if not row.photo_url and photo_url:
            row.photo_url = photo_url
        if not row.slmc_number and slmc_number:
            row.slmc_number = slmc_number.strip()

        if specialty_codes:
            existing_spec_ids = set(
                (
                    await self._session.execute(
                        select(DoctorSpecialtyORM.specialty_id).where(
                            DoctorSpecialtyORM.doctor_id == row.id
                        )
                    )
                )
                .scalars()
                .all()
            )
            resolved = await self.resolve_specialty_codes(specialty_codes)
            for code in specialty_codes:
                spec = resolved.get(code)
                if spec is not None and spec.id not in existing_spec_ids:
                    self._session.add(
                        DoctorSpecialtyORM(
                            doctor_id=row.id,
                            specialty_id=spec.id,
                            is_primary=len(existing_spec_ids) == 0,
                        )
                    )
                    existing_spec_ids.add(spec.id)

        await self.upsert_doctor_source_link(
            source_id=source_id,
            external_source_key=external_source_key,
            doctor_id=row.id,
        )
        await self._record_revision(
            entity_type=CatalogEntityType.DOCTOR,
            entity_id=row.id,
            action=CatalogRevisionAction.MERGE,
            before_snapshot=before,
            after_snapshot=_doctor_snapshot(row),
            actor_user_id=actor_user_id,
            reason=reason,
        )
        await self._session.commit()

        await self._upsert_hospital_affiliation_if_matched(
            doctor_id=row.id,
            hospital_name=hospital_name,
            branch_name=branch_name,
            booking_url=booking_url,
            source_id=source_id,
            source_label=source_label,
            source_url=source_url,
            observed_at=observed_at,
            actor_user_id=actor_user_id,
            reason=reason,
        )

        hydrated = await self.get_doctor_by_id(row.id, include_inactive=True)
        assert hydrated is not None
        return hydrated

    async def apply_approved_hospital_staged_change(
        self,
        *,
        actor_user_id: UUID,
        matched_hospital_id: UUID | None,
        hospital_name: str,
        branch_name: str | None,
        address: str | None,
        city: str | None,
        district: str | None,
        phone: str | None,
        website_url: str | None,
        default_booking_url: str | None,
        reason: str,
    ) -> Hospital:
        if matched_hospital_id is None:
            return await self.create_hospital(
                name_i18n={"en": hospital_name},
                branch_name=branch_name,
                address=address,
                city=city,
                district=district,
                province=None,
                latitude=None,
                longitude=None,
                phone=phone,
                website_url=website_url,
                default_booking_url=default_booking_url,
                actor_user_id=actor_user_id,
                reason=reason,
            )
        raw_updates: dict[str, Any] = {
            "name_i18n": {"en": hospital_name} if hospital_name else None,
            "branch_name": branch_name,
            "address": address,
            "city": city,
            "district": district,
            "phone": phone,
            "website_url": website_url,
            "default_booking_url": default_booking_url,
        }
        filtered_updates = {k: v for k, v in raw_updates.items() if v is not None}
        return await self.update_hospital(
            matched_hospital_id,
            updates=filtered_updates,
            actor_user_id=actor_user_id,
            reason=reason,
        )
