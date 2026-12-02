from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.deep_research.persistence.models import (
    ResearchBrief,
    ResearchDocument,
    ResearchMessage,
    ResearchProject,
    ResearchRun,
)
from app.shared.exceptions import AppError, ConflictError, NotFoundError

DEFAULT_PROJECT_TITLE = "Untitled research"
BRIEF_STATUS_DRAFT = "draft"
BRIEF_STATUS_PENDING_VERIFICATION = "pending_verification"
BRIEF_STATUS_ACCEPTED = "accepted"
BRIEF_STATUS_SUPERSEDED = "superseded"
RUN_STATUS_QUEUED = "queued"
RUN_STATUS_RUNNING = "running"
RUN_STATUS_COMPLETED = "completed"
ACTIVE_RUN_STATUSES = frozenset({RUN_STATUS_QUEUED, RUN_STATUS_RUNNING})
DOCUMENT_KIND_FINAL = "final_report"


class ProjectRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def create_project(
        self, user_id: UUID, title: str | None = None
    ) -> ResearchProject:
        project = ResearchProject(
            user_id=user_id,
            title=(title.strip() if title and title.strip() else DEFAULT_PROJECT_TITLE),
        )
        self._db.add(project)
        await self._db.commit()
        await self._db.refresh(project)
        return project

    async def list_projects(self, user_id: UUID) -> list[ResearchProject]:
        result = await self._db.scalars(
            select(ResearchProject)
            .where(ResearchProject.user_id == user_id)
            .order_by(ResearchProject.updated_at.desc())
        )
        return list(result.all())

    async def get_project_for_user(
        self, user_id: UUID, project_id: UUID
    ) -> ResearchProject:
        project = await self._db.scalar(
            select(ResearchProject).where(
                ResearchProject.id == project_id,
                ResearchProject.user_id == user_id,
            )
        )
        if project is None:
            raise NotFoundError("Project not found")
        return project

    async def get_project_for_update(
        self, user_id: UUID, project_id: UUID
    ) -> ResearchProject:
        """Lock the Project row for Accept / Scoping / revise write TX."""
        project = await self._db.scalar(
            select(ResearchProject)
            .where(
                ResearchProject.id == project_id,
                ResearchProject.user_id == user_id,
            )
            .with_for_update()
        )
        if project is None:
            raise NotFoundError("Project not found")
        return project

    async def get_brief(self, brief_id: UUID) -> ResearchBrief | None:
        return await self._db.scalar(
            select(ResearchBrief).where(ResearchBrief.id == brief_id)
        )

    async def get_latest_run(self, project_id: UUID) -> ResearchRun | None:
        return await self._db.scalar(
            select(ResearchRun)
            .where(ResearchRun.project_id == project_id)
            .order_by(ResearchRun.created_at.desc())
            .limit(1)
        )

    async def get_run_for_user(
        self, user_id: UUID, project_id: UUID, run_id: UUID
    ) -> ResearchRun:
        await self.get_project_for_user(user_id, project_id)
        run = await self._db.scalar(
            select(ResearchRun).where(
                ResearchRun.id == run_id,
                ResearchRun.project_id == project_id,
            )
        )
        if run is None:
            raise NotFoundError("Run not found")
        return run

    async def has_active_run(self, project_id: UUID) -> bool:
        run_id = await self._db.scalar(
            select(ResearchRun.id)
            .where(
                ResearchRun.project_id == project_id,
                ResearchRun.status.in_(ACTIVE_RUN_STATUSES),
            )
            .limit(1)
        )
        return run_id is not None

    async def assert_no_active_run(self, project_id: UUID) -> None:
        if await self.has_active_run(project_id):
            raise ConflictError(
                "An active research run already exists for this project"
            )

    async def list_messages(self, project_id: UUID) -> list[ResearchMessage]:
        result = await self._db.scalars(
            select(ResearchMessage)
            .where(ResearchMessage.project_id == project_id)
            .order_by(ResearchMessage.created_at.asc())
        )
        return list(result.all())

    async def add_message(
        self, project_id: UUID, role: str, content: str, *, commit: bool = True
    ) -> ResearchMessage:
        message = ResearchMessage(
            project_id=project_id,
            role=role,
            content=content,
        )
        self._db.add(message)
        if commit:
            await self._db.commit()
            await self._db.refresh(message)
        else:
            await self._db.flush()
            await self._db.refresh(message)
        return message

    async def complete_verification_turn(
        self,
        project: ResearchProject,
        *,
        assistant_text: str,
        content: dict[str, Any],
        report_theme: str,
    ) -> ResearchBrief:
        """Persist assistant Message + pending_verification Brief in one TX."""
        await self.add_message(
            project.id, role="assistant", content=assistant_text, commit=False
        )
        brief = await self._write_pending_verification_brief(
            project,
            content=content,
            report_theme=report_theme,
        )
        await self._db.commit()
        await self._db.refresh(brief)
        await self._db.refresh(project)
        return brief

    async def accept_brief_and_create_run(
        self, user_id: UUID, project_id: UUID
    ) -> ResearchRun:
        """Require pending_verification Brief → accepted + queued Run in one TX."""
        project = await self.get_project_for_update(user_id, project_id)
        await self.assert_no_active_run(project_id)

        if project.current_brief_id is None:
            raise AppError("Current brief must be pending_verification")
        brief = await self.get_brief(project.current_brief_id)
        if brief is None or brief.status != BRIEF_STATUS_PENDING_VERIFICATION:
            raise AppError("Current brief must be pending_verification")

        brief.status = BRIEF_STATUS_ACCEPTED
        run_id = uuid4()
        run = ResearchRun(
            id=run_id,
            project_id=project.id,
            brief_id=brief.id,
            status=RUN_STATUS_QUEUED,
            thread_id=f"research-run-{run_id}",
        )
        self._db.add(run)
        try:
            await self._db.commit()
        except IntegrityError as exc:
            await self._db.rollback()
            raise ConflictError(
                "An active research run already exists for this project"
            ) from exc
        await self._db.refresh(run)
        await self._db.refresh(brief)
        await self._db.refresh(project)
        return run

    async def revise_brief(self, user_id: UUID, project_id: UUID) -> ResearchBrief:
        """Create a new draft Brief, supersede prior current, update pointer."""
        project = await self.get_project_for_update(user_id, project_id)
        await self.assert_no_active_run(project_id)

        if project.current_brief_id is None:
            raise AppError("No current brief to revise")
        prior = await self.get_brief(project.current_brief_id)
        if prior is None:
            raise AppError("No current brief to revise")

        prior.status = BRIEF_STATUS_SUPERSEDED
        next_version = await self._next_brief_version(project.id)
        created = ResearchBrief(
            project_id=project.id,
            version=next_version,
            status=BRIEF_STATUS_DRAFT,
            report_theme=prior.report_theme,
            content={},
        )
        self._db.add(created)
        await self._db.flush()
        project.current_brief_id = created.id
        await self._db.commit()
        await self._db.refresh(created)
        await self._db.refresh(prior)
        await self._db.refresh(project)
        return created

    async def _write_pending_verification_brief(
        self,
        project: ResearchProject,
        *,
        content: dict[str, Any],
        report_theme: str,
    ) -> ResearchBrief:
        """Create a new Brief, or update current when still draft/pending."""
        brief: ResearchBrief | None = None
        if project.current_brief_id is not None:
            brief = await self.get_brief(project.current_brief_id)

        updatable = brief is not None and brief.status in {
            "draft",
            BRIEF_STATUS_PENDING_VERIFICATION,
        }
        if updatable and brief is not None:
            brief.status = BRIEF_STATUS_PENDING_VERIFICATION
            brief.report_theme = report_theme
            brief.content = content
            await self._db.flush()
            return brief

        next_version = await self._next_brief_version(project.id)
        created = ResearchBrief(
            project_id=project.id,
            version=next_version,
            status=BRIEF_STATUS_PENDING_VERIFICATION,
            report_theme=report_theme,
            content=content,
        )
        self._db.add(created)
        await self._db.flush()
        project.current_brief_id = created.id
        return created

    async def _next_brief_version(self, project_id: UUID) -> int:
        current_max = await self._db.scalar(
            select(func.coalesce(func.max(ResearchBrief.version), 0)).where(
                ResearchBrief.project_id == project_id
            )
        )
        return int(current_max or 0) + 1

    async def list_documents(
        self, project_id: UUID, *, run_id: UUID | None = None
    ) -> list[ResearchDocument]:
        stmt = select(ResearchDocument).where(
            ResearchDocument.project_id == project_id
        )
        if run_id is not None:
            stmt = stmt.where(ResearchDocument.run_id == run_id)
        stmt = stmt.order_by(ResearchDocument.created_at.desc())
        result = await self._db.scalars(stmt)
        return list(result.all())

    async def get_document_for_user(
        self, user_id: UUID, project_id: UUID, document_id: UUID
    ) -> ResearchDocument:
        await self.get_project_for_user(user_id, project_id)
        doc = await self._db.scalar(
            select(ResearchDocument).where(
                ResearchDocument.id == document_id,
                ResearchDocument.project_id == project_id,
            )
        )
        if doc is None:
            raise NotFoundError("Document not found")
        return doc

    async def get_current_final_document_id(self, project_id: UUID) -> UUID | None:
        """final_report of the latest completed Run, if any."""
        latest_completed = await self._db.scalar(
            select(ResearchRun)
            .where(
                ResearchRun.project_id == project_id,
                ResearchRun.status == RUN_STATUS_COMPLETED,
            )
            .order_by(ResearchRun.created_at.desc())
            .limit(1)
        )
        if latest_completed is None:
            return None
        doc_id = await self._db.scalar(
            select(ResearchDocument.id).where(
                ResearchDocument.run_id == latest_completed.id,
                ResearchDocument.kind == DOCUMENT_KIND_FINAL,
            )
        )
        return doc_id
