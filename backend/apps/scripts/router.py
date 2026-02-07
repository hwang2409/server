from fastapi import APIRouter, HTTPException, Request, Depends
from pydantic import BaseModel
from pathlib import Path
import traceback
import re
import time

from backend.apps.scripts.loader import ScriptLoader, endpoint
from backend.apps.auth.auth import require_admin


# Initialize script loader
SCRIPTS_DIR = Path(__file__).parent.parent.parent.parent / "scripts"
script_loader = ScriptLoader(SCRIPTS_DIR)

# Load scripts on startup
script_loader.load_all()

router = APIRouter()


class ScriptInfo(BaseModel):
    name: str
    description: str
    endpoints: list[dict]
    error: str | None


class EndpointInfo(BaseModel):
    name: str
    path: str
    method: str
    description: str
    parameters: list[dict]
    script_name: str


class CreateScriptRequest(BaseModel):
    name: str
    content: str


class UpdateScriptRequest(BaseModel):
    content: str


@router.get("/")
async def list_scripts() -> list[ScriptInfo]:
    """List all loaded scripts."""
    scripts = script_loader.list_scripts()
    return [
        ScriptInfo(
            name=s.name,
            description=s.description,
            endpoints=[
                {
                    "name": ep.name,
                    "path": ep.path,
                    "method": ep.method,
                    "description": ep.description,
                    "parameters": ep.parameters,
                }
                for ep in s.endpoints
            ],
            error=s.error,
        )
        for s in scripts
    ]


@router.get("/endpoints")
async def list_endpoints() -> list[EndpointInfo]:
    """List all available endpoints from all scripts."""
    endpoints = script_loader.get_all_endpoints()
    return [
        EndpointInfo(
            name=ep.name,
            path=f"/api/scripts/{ep.script_name}{ep.path}",
            method=ep.method,
            description=ep.description,
            parameters=ep.parameters,
            script_name=ep.script_name,
        )
        for ep in endpoints
    ]


@router.post("/reload")
async def reload_all_scripts():
    """Reload all scripts."""
    script_loader.reload_all()
    return {"status": "reloaded", "scripts": len(script_loader.list_scripts())}


@router.post("/reload/{script_name}")
async def reload_script(script_name: str):
    """Reload a specific script."""
    script = script_loader.reload_script(script_name)
    if not script:
        raise HTTPException(status_code=404, detail=f"Script '{script_name}' not found")
    return {
        "status": "reloaded",
        "script": script_name,
        "endpoints": len(script.endpoints),
        "error": script.error,
    }


# Admin-only endpoints for managing scripts

@router.post("/create")
async def create_script(
    request: CreateScriptRequest,
    user: dict = Depends(require_admin),
):
    """Create a new script (admin only)."""
    # Validate script name
    if not re.match(r'^[a-zA-Z][a-zA-Z0-9_]*$', request.name):
        raise HTTPException(
            status_code=400,
            detail="Script name must start with a letter and contain only letters, numbers, and underscores",
        )

    script_path = SCRIPTS_DIR / f"{request.name}.py"

    if script_path.exists():
        raise HTTPException(
            status_code=400,
            detail=f"Script '{request.name}' already exists",
        )

    # Ensure scripts directory exists
    SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)

    # Write the script
    script_path.write_text(request.content)

    # Reload to pick up the new script
    script_loader.reload_all()
    script = script_loader.get_script(request.name)

    return {
        "status": "created",
        "name": request.name,
        "endpoints": len(script.endpoints) if script else 0,
        "error": script.error if script else None,
    }


@router.get("/content/{script_name}")
async def get_script_content(
    script_name: str,
    user: dict = Depends(require_admin),
):
    """Get script source code (admin only)."""
    script_path = SCRIPTS_DIR / f"{script_name}.py"

    if not script_path.exists():
        raise HTTPException(status_code=404, detail=f"Script '{script_name}' not found")

    return {
        "name": script_name,
        "content": script_path.read_text(),
    }


@router.put("/content/{script_name}")
async def update_script(
    script_name: str,
    request: UpdateScriptRequest,
    user: dict = Depends(require_admin),
):
    """Update script content (admin only)."""
    script_path = SCRIPTS_DIR / f"{script_name}.py"

    if not script_path.exists():
        raise HTTPException(status_code=404, detail=f"Script '{script_name}' not found")

    # Write the updated script
    script_path.write_text(request.content)

    # Reload the script
    script = script_loader.reload_script(script_name)

    return {
        "status": "updated",
        "name": script_name,
        "endpoints": len(script.endpoints) if script else 0,
        "error": script.error if script else None,
    }


@router.delete("/{script_name}")
async def delete_script(
    script_name: str,
    user: dict = Depends(require_admin),
):
    """Delete a script (admin only)."""
    script_path = SCRIPTS_DIR / f"{script_name}.py"

    if not script_path.exists():
        raise HTTPException(status_code=404, detail=f"Script '{script_name}' not found")

    # Delete the file
    script_path.unlink()

    # Reload to remove from registry
    script_loader.reload_all()

    return {"status": "deleted", "name": script_name}


# Dynamic endpoint execution (must be last due to catch-all path)

@router.api_route("/{script_name}/{path:path}", methods=["GET", "POST"])
async def execute_endpoint(script_name: str, path: str, request: Request):
    """Execute a script endpoint dynamically."""
    # Find the endpoint
    ep = script_loader.find_endpoint(script_name, f"/{path}")
    if not ep:
        raise HTTPException(
            status_code=404,
            detail=f"Endpoint '/{path}' not found in script '{script_name}'"
        )

    # Check method
    if request.method != ep.method:
        raise HTTPException(
            status_code=405,
            detail=f"Method {request.method} not allowed. Use {ep.method}."
        )

    # Get parameters
    try:
        if request.method == "POST":
            body = await request.json()
            if not isinstance(body, dict):
                body = {"data": body}
        else:
            body = dict(request.query_params)
    except Exception:
        body = {}

    # Call the handler
    from backend.apps.events.event_log import event_log

    t0 = time.time()
    try:
        result = ep.handler(**body)

        # Handle async functions
        if hasattr(result, "__await__"):
            result = await result

        duration_ms = int((time.time() - t0) * 1000)
        result_str = str(result)[:200] if result is not None else None
        event_log.log(
            "script", "success",
            f"{script_name}/{path} executed",
            detail={"script": script_name, "endpoint": f"/{path}", "params": body, "result": result_str, "source": "http"},
            duration_ms=duration_ms,
        )
        return {"result": result}
    except TypeError as e:
        duration_ms = int((time.time() - t0) * 1000)
        event_log.log(
            "script", "error",
            f"{script_name}/{path} failed: {e}",
            detail={"script": script_name, "endpoint": f"/{path}", "params": body, "error": str(e), "source": "http"},
            duration_ms=duration_ms,
        )
        # Parameter mismatch
        raise HTTPException(
            status_code=400,
            detail=f"Invalid parameters: {str(e)}. Expected: {ep.parameters}"
        )
    except Exception as e:
        duration_ms = int((time.time() - t0) * 1000)
        event_log.log(
            "script", "error",
            f"{script_name}/{path} failed: {e}",
            detail={"script": script_name, "endpoint": f"/{path}", "params": body, "error": str(e), "source": "http"},
            duration_ms=duration_ms,
        )
        raise HTTPException(
            status_code=500,
            detail=f"Execution error: {str(e)}\n{traceback.format_exc()}"
        )


# Re-export the endpoint decorator for scripts to use
__all__ = ["endpoint", "script_loader"]
