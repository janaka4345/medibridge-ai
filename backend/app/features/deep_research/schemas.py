from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class BriefSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: str


class RunSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: str


class ProjectCreateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)


class ProjectListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str | None
    created_at: datetime
    updated_at: datetime


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str | None
    created_at: datetime
    updated_at: datetime
    current_final_document_id: UUID | None = None
    current_brief: BriefSummary | None = None
    latest_run: RunSummary | None = None


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: str
    content: str
    created_at: datetime


class UIMessagePart(BaseModel):
    type: str
    text: str | None = None


class UIMessage(BaseModel):
    role: str
    parts: list[UIMessagePart] = Field(default_factory=list)
    content: str | None = None


class ClarifyRequest(BaseModel):
    messages: list[UIMessage] = Field(default_factory=list)


class ScopingOutcome(BaseModel):
    kind: Literal["clarification", "verification"]
    brief_id: UUID | None = None


class AcceptResponse(BaseModel):
    run_id: UUID


class ReviseBriefResponse(BaseModel):
    brief_id: UUID


class RunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    brief_id: UUID
    status: str
    thread_id: str
    created_at: datetime
    updated_at: datetime


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    run_id: UUID
    kind: Literal["final_report", "intermediate_report"]
    title: str
    object_key: str
    content_type: str
    byte_size: int
    created_at: datetime
