from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ingestion.application.ports import CatalogGateway
from app.modules.ingestion.domain.errors import (
    CrawlRunNotFoundError,
    InvalidIngestionStateError,
)
from app.modules.ingestion.domain.models import (
    CrawlRunStatus,
    ReconcileResult,
    StagedChangeType,
    StagedEntityType,
    StagedItem,
    StagedItemIngestStatus,
)
from app.modules.ingestion.domain.reconcile import (
    compute_doctor_diff,
    compute_hospital_diff,
)
from app.modules.ingestion.infrastructure.repository import IngestionRepository


class IngestionReconciler:
    """Phase-2 reconciler running as app_user via CatalogGateway (catalog/interface.py)."""

    def __init__(self, session: AsyncSession, catalog: CatalogGateway) -> None:
        self._session = session
        self._repo = IngestionRepository(session)
        self._catalog = catalog

    async def reconcile_crawl_run(self, crawl_run_id: UUID) -> ReconcileResult:
        run = await self._repo.get_crawl_run_by_id(crawl_run_id)
        if run is None:
            raise CrawlRunNotFoundError(f"CrawlRun '{crawl_run_id}' not found")
        if run.status == CrawlRunStatus.DRIFT_ABORTED:
            raise InvalidIngestionStateError(
                f"CrawlRun '{crawl_run_id}' was drift_aborted and cannot be reconciled"
            )
        if run.status == CrawlRunStatus.COMPLETED:
            return ReconcileResult(
                crawl_run_id=crawl_run_id,
                status=run.status,
                items_processed=0,
                items_suppressed_opt_out=run.items_suppressed_opt_out,
                items_unchanged_heartbeat=run.items_unchanged_heartbeat,
                staged_changes_created=run.staged_changes_created,
            )

        await self._repo.update_crawl_run_status(crawl_run_id, status=CrawlRunStatus.RECONCILING)

        items = await self._repo.list_raw_staged_items(crawl_run_id)
        suppressed_count = 0
        heartbeat_count = 0
        staged_changes_count = 0
        unmapped_specialty_count = 0

        for item in items:
            if item.entity_type == StagedEntityType.DOCTOR_PROFILE:
                outcome, unmapped = await self._reconcile_doctor_item(item)
            else:
                outcome, unmapped = await self._reconcile_hospital_item(item)

            if outcome == "suppressed":
                suppressed_count += 1
            elif outcome == "heartbeat":
                heartbeat_count += 1
            elif outcome == "staged":
                staged_changes_count += 1
                unmapped_specialty_count += unmapped

        await self._repo.update_crawl_run_status(
            crawl_run_id,
            status=CrawlRunStatus.COMPLETED,
            items_suppressed_opt_out=suppressed_count,
            items_unchanged_heartbeat=heartbeat_count,
            staged_changes_created=staged_changes_count,
            finished_at=datetime.now(UTC),
        )
        return ReconcileResult(
            crawl_run_id=crawl_run_id,
            status=CrawlRunStatus.COMPLETED,
            items_processed=len(items),
            items_suppressed_opt_out=suppressed_count,
            items_unchanged_heartbeat=heartbeat_count,
            staged_changes_created=staged_changes_count,
            unmapped_specialty_count=unmapped_specialty_count,
        )

    async def _reconcile_doctor_item(self, item: StagedItem) -> tuple[str, int]:
        payload = item.payload
        canonical_name = str(payload.get("canonical_name") or "").strip()
        slmc_number = payload.get("slmc_number")
        slmc_str = str(slmc_number).strip() if slmc_number else None

        # 1. PDPA opt-out tombstone check (never resurrect suppressed doctors)
        if await self._catalog.is_doctor_suppressed_opt_out(
            canonical_name=canonical_name,
            slmc_number=slmc_str,
        ):
            await self._repo.mark_staged_item_status(
                item.id, StagedItemIngestStatus.SUPPRESSED_OPT_OUT
            )
            await self._session.commit()
            return "suppressed", 0

        # 2. Resolve specialty_aliases; preserve unmapped labels for admin mapping
        raw_labels = [
            str(lbl).strip()
            for lbl in (payload.get("raw_specialty_labels") or [])
            if str(lbl).strip()
        ]
        resolved_map = await self._catalog.resolve_specialty_codes(raw_labels)
        resolved_codes_list: list[str] = []
        unmapped_labels: list[str] = []
        for label in raw_labels:
            code = resolved_map.get(label)
            if code is not None:
                if code not in resolved_codes_list:
                    resolved_codes_list.append(code)
            elif label not in unmapped_labels:
                unmapped_labels.append(label)

        # 3. 3-step deduplication: slmc_number -> (source_id, external_source_key) -> pg_trgm
        match = await self._catalog.match_doctor(
            source_id=item.source_id,
            external_source_key=item.external_source_key,
            canonical_name=canonical_name,
            slmc_number=slmc_str,
        )

        if match.matched_doctor is not None:
            existing = match.matched_doctor
            diffs = compute_doctor_diff(
                existing_canonical_name=existing.canonical_name,
                existing_title=existing.title,
                existing_qualifications_text=existing.qualifications_text,
                existing_photo_url=existing.photo_url,
                existing_slmc_number=existing.slmc_number,
                existing_specialty_codes=existing.specialty_codes,
                proposed_payload=payload,
                resolved_specialty_codes=tuple(resolved_codes_list),
            )
            if not diffs and not unmapped_labels:
                await self._catalog.touch_doctor_heartbeat(
                    doctor_id=existing.id,
                    source_id=item.source_id,
                    hospital_name=payload.get("hospital_name"),
                    observed_at=item.scraped_at,
                )
                await self._repo.mark_staged_item_status(
                    item.id, StagedItemIngestStatus.UNCHANGED_HEARTBEAT
                )
                await self._session.commit()
                return "heartbeat", 0

            await self._repo.create_staged_change(
                crawl_run_id=item.crawl_run_id,
                staged_item_id=item.id,
                source_id=item.source_id,
                entity_type=item.entity_type,
                external_source_key=item.external_source_key,
                change_type=StagedChangeType.UPDATE,
                matched_entity_id=existing.id,
                match_method=match.match_method,
                duplicate_candidates=[],
                proposed_payload=payload,
                diff_fields=diffs,
                resolved_specialty_codes=resolved_codes_list,
                unmapped_specialty_labels=unmapped_labels,
            )
            await self._repo.mark_staged_item_status(item.id, StagedItemIngestStatus.RECONCILED)
            await self._session.commit()
            return "staged", len(unmapped_labels)

        if match.candidates:
            candidate_dicts = [
                {
                    "doctor_id": str(c.doctor_id),
                    "canonical_name": c.canonical_name,
                    "similarity": c.similarity,
                }
                for c in match.candidates
            ]
            await self._repo.create_staged_change(
                crawl_run_id=item.crawl_run_id,
                staged_item_id=item.id,
                source_id=item.source_id,
                entity_type=item.entity_type,
                external_source_key=item.external_source_key,
                change_type=StagedChangeType.DUPLICATE_CANDIDATE,
                matched_entity_id=None,
                match_method="pg_trgm",
                duplicate_candidates=candidate_dicts,
                proposed_payload=payload,
                diff_fields={},
                resolved_specialty_codes=resolved_codes_list,
                unmapped_specialty_labels=unmapped_labels,
            )
            await self._repo.mark_staged_item_status(item.id, StagedItemIngestStatus.RECONCILED)
            await self._session.commit()
            return "staged", len(unmapped_labels)

        await self._repo.create_staged_change(
            crawl_run_id=item.crawl_run_id,
            staged_item_id=item.id,
            source_id=item.source_id,
            entity_type=item.entity_type,
            external_source_key=item.external_source_key,
            change_type=StagedChangeType.NEW,
            matched_entity_id=None,
            match_method=None,
            duplicate_candidates=[],
            proposed_payload=payload,
            diff_fields={},
            resolved_specialty_codes=resolved_codes_list,
            unmapped_specialty_labels=unmapped_labels,
        )
        await self._repo.mark_staged_item_status(item.id, StagedItemIngestStatus.RECONCILED)
        await self._session.commit()
        return "staged", len(unmapped_labels)

    async def _reconcile_hospital_item(self, item: StagedItem) -> tuple[str, int]:
        payload = item.payload
        hospital_name = str(payload.get("hospital_name") or "").strip()
        branch_name = payload.get("branch_name")
        branch_str = str(branch_name).strip() if branch_name else None

        existing = await self._catalog.find_hospital(
            hospital_name=hospital_name,
            branch_name=branch_str,
        )
        if existing is not None:
            diffs = compute_hospital_diff(
                existing_name_en=existing.name_en,
                existing_branch_name=existing.branch_name,
                existing_address=existing.address,
                existing_city=existing.city,
                existing_district=existing.district,
                existing_phone=existing.phone,
                existing_website_url=existing.website_url,
                existing_default_booking_url=existing.default_booking_url,
                proposed_payload=payload,
            )
            if not diffs:
                await self._repo.mark_staged_item_status(
                    item.id, StagedItemIngestStatus.UNCHANGED_HEARTBEAT
                )
                await self._session.commit()
                return "heartbeat", 0

            await self._repo.create_staged_change(
                crawl_run_id=item.crawl_run_id,
                staged_item_id=item.id,
                source_id=item.source_id,
                entity_type=item.entity_type,
                external_source_key=item.external_source_key,
                change_type=StagedChangeType.UPDATE,
                matched_entity_id=existing.id,
                match_method="hospital_name",
                duplicate_candidates=[],
                proposed_payload=payload,
                diff_fields=diffs,
                resolved_specialty_codes=[],
                unmapped_specialty_labels=[],
            )
            await self._repo.mark_staged_item_status(item.id, StagedItemIngestStatus.RECONCILED)
            await self._session.commit()
            return "staged", 0

        await self._repo.create_staged_change(
            crawl_run_id=item.crawl_run_id,
            staged_item_id=item.id,
            source_id=item.source_id,
            entity_type=item.entity_type,
            external_source_key=item.external_source_key,
            change_type=StagedChangeType.NEW,
            matched_entity_id=None,
            match_method=None,
            duplicate_candidates=[],
            proposed_payload=payload,
            diff_fields={},
            resolved_specialty_codes=[],
            unmapped_specialty_labels=[],
        )
        await self._repo.mark_staged_item_status(item.id, StagedItemIngestStatus.RECONCILED)
        await self._session.commit()
        return "staged", 0
