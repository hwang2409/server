from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.apps.models.registry import model_registry


router = APIRouter()


class ModelInfo(BaseModel):
    name: str
    type: str  # e.g., "embedding", "classification", "generation"
    loaded: bool
    memory_mb: float | None = None


class LoadModelRequest(BaseModel):
    name: str
    config: dict | None = None


@router.get("/")
async def list_models() -> list[ModelInfo]:
    """List all available models."""
    return model_registry.list_models()


@router.get("/{model_name}")
async def get_model(model_name: str) -> ModelInfo:
    """Get info about a specific model."""
    model = model_registry.get_model(model_name)
    if not model:
        raise HTTPException(status_code=404, detail=f"Model '{model_name}' not found")
    return model


@router.post("/{model_name}/load")
async def load_model(model_name: str, request: LoadModelRequest | None = None):
    """Load a model into memory."""
    config = request.config if request else None
    success = await model_registry.load_model(model_name, config)
    if not success:
        raise HTTPException(status_code=400, detail=f"Failed to load model '{model_name}'")
    return {"status": "loaded", "model": model_name}


@router.post("/{model_name}/unload")
async def unload_model(model_name: str):
    """Unload a model from memory."""
    success = await model_registry.unload_model(model_name)
    if not success:
        raise HTTPException(status_code=400, detail=f"Failed to unload model '{model_name}'")
    return {"status": "unloaded", "model": model_name}
