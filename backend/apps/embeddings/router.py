from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.apps.models.registry import model_registry


router = APIRouter()


class EmbeddingRequest(BaseModel):
    model: str
    input: str | list[str]


class EmbeddingResponse(BaseModel):
    model: str
    embeddings: list[list[float]]
    dimensions: int


@router.post("/generate")
async def generate_embeddings(request: EmbeddingRequest) -> EmbeddingResponse:
    """Generate embeddings for text input."""
    model_info = model_registry.get_model(request.model)

    if not model_info:
        raise HTTPException(status_code=404, detail=f"Model '{request.model}' not found")

    if not model_info["loaded"]:
        raise HTTPException(
            status_code=400,
            detail=f"Model '{request.model}' is not loaded.",
        )

    if model_info["type"] != "embedding":
        raise HTTPException(
            status_code=400,
            detail=f"Model '{request.model}' is not an embedding model.",
        )

    # Normalize input to list
    inputs = [request.input] if isinstance(request.input, str) else request.input

    # TODO: Implement actual embedding generation
    # Placeholder: return zero vectors
    dimensions = 384  # Common embedding size
    embeddings = [[0.0] * dimensions for _ in inputs]

    return EmbeddingResponse(
        model=request.model,
        embeddings=embeddings,
        dimensions=dimensions,
    )


@router.get("/models")
async def list_embedding_models():
    """List available embedding models."""
    all_models = model_registry.list_models()
    return [m for m in all_models if m["type"] == "embedding"]
