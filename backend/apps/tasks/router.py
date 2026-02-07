from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.apps.auth.auth import require_admin
from backend.apps.tasks.scheduler import task_scheduler

router = APIRouter()


class TaskCreate(BaseModel):
    name: str
    cron: str
    script_name: str
    endpoint_path: str
    params: dict | None = None
    enabled: bool = True


class TaskUpdate(BaseModel):
    name: str | None = None
    cron: str | None = None
    script_name: str | None = None
    endpoint_path: str | None = None
    params: dict | None = None
    enabled: bool | None = None


@router.get("/")
async def list_tasks():
    return task_scheduler.list_tasks()


@router.get("/{task_id}")
async def get_task(task_id: str):
    task = task_scheduler.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.post("/")
async def create_task(body: TaskCreate, user: dict = Depends(require_admin)):
    try:
        task = task_scheduler.create_task(
            name=body.name,
            cron=body.cron,
            script_name=body.script_name,
            endpoint_path=body.endpoint_path,
            params=body.params,
            enabled=body.enabled,
        )
        return task
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/{task_id}")
async def update_task(task_id: str, body: TaskUpdate, user: dict = Depends(require_admin)):
    updates = body.model_dump(exclude_none=True)
    try:
        task = task_scheduler.update_task(task_id, **updates)
        return task
    except KeyError:
        raise HTTPException(status_code=404, detail="Task not found")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/{task_id}")
async def delete_task(task_id: str, user: dict = Depends(require_admin)):
    try:
        task_scheduler.delete_task(task_id)
        return {"status": "deleted"}
    except KeyError:
        raise HTTPException(status_code=404, detail="Task not found")


@router.post("/{task_id}/run")
async def run_task(task_id: str, user: dict = Depends(require_admin)):
    try:
        result = await task_scheduler.run_task(task_id)
        return result
    except KeyError:
        raise HTTPException(status_code=404, detail="Task not found")


@router.get("/{task_id}/history")
async def get_history(task_id: str):
    task = task_scheduler.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task_scheduler.get_history(task_id)
