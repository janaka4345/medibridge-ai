from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.shared.config import Settings, get_settings

router = APIRouter(prefix="/api", tags=["config"])


class RuntimeFeatures(BaseModel):
    discovery: bool
    manualDirectory: bool
    devAllowDraft: bool


class RuntimeConfigResponse(BaseModel):
    appEnv: str
    clerkPublishableKey: str
    features: RuntimeFeatures


@router.get("/config", response_model=RuntimeConfigResponse)
async def get_runtime_config(
    settings: Annotated[Settings, Depends(get_settings)],
) -> RuntimeConfigResponse:
    return RuntimeConfigResponse(
        appEnv=settings.app_env,
        clerkPublishableKey=settings.clerk_publishable_key,
        features=RuntimeFeatures(
            discovery=settings.feature_discovery,
            manualDirectory=settings.feature_manual_directory,
            devAllowDraft=settings.dev_allow_draft,
        ),
    )
