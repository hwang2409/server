"""API Key management endpoints."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from backend.apps.apikeys.storage import api_key_store
from backend.apps.auth.auth import require_admin


router = APIRouter()


class APIKeyInfo(BaseModel):
    id: str
    name: str
    env_var: str
    placeholder: str
    is_set: bool
    masked: str


class APIKeysUpdate(BaseModel):
    keys: dict[str, str]


@router.get("/", response_model=list[APIKeyInfo])
async def get_api_keys(_: dict = Depends(require_admin)) -> list[APIKeyInfo]:
    """Get all API key definitions with their current state."""
    return [APIKeyInfo(**k) for k in api_key_store.get_all()]


@router.put("/")
async def update_api_keys(data: APIKeysUpdate, _: dict = Depends(require_admin)):
    """Update API keys. Empty string values will clear the key."""
    api_key_store.set_all(data.keys)
    return {"status": "updated"}
