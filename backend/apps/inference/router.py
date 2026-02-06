from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Any

from backend.apps.models.registry import model_registry


router = APIRouter()


class InferenceRequest(BaseModel):
    model: str
    input: Any
    parameters: dict | None = None


class InferenceResponse(BaseModel):
    model: str
    output: Any
    metadata: dict | None = None


@router.post("/run")
async def run_inference(request: InferenceRequest) -> InferenceResponse:
    """Run inference on a loaded model."""
    model_info = model_registry.get_model(request.model)

    if not model_info:
        raise HTTPException(status_code=404, detail=f"Model '{request.model}' not found")

    if not model_info["loaded"]:
        raise HTTPException(
            status_code=400,
            detail=f"Model '{request.model}' is not loaded. Call /api/models/{request.model}/load first.",
        )

    instance = model_registry.get_instance(request.model)

    # TODO: Implement actual inference based on model type
    # This is a placeholder that returns the input
    output = {
        "message": "Inference not yet implemented",
        "input_received": request.input,
    }

    return InferenceResponse(
        model=request.model,
        output=output,
        metadata={"parameters": request.parameters},
    )


@router.post("/batch")
async def run_batch_inference(requests: list[InferenceRequest]) -> list[InferenceResponse]:
    """Run batch inference on multiple inputs."""
    results = []
    for req in requests:
        result = await run_inference(req)
        results.append(result)
    return results
