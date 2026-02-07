import asyncio
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from croniter import croniter

from backend.apps.scripts.router import script_loader

DATA_DIR = Path(__file__).resolve().parents[3] / "data"
TASKS_FILE = DATA_DIR / "scheduled_tasks.json"
HISTORY_FILE = DATA_DIR / "task_history.json"

MAX_HISTORY_PER_TASK = 20
TICK_INTERVAL = 10


class TaskScheduler:
    def __init__(self):
        self._tasks: dict[str, dict] = {}
        self._history: dict[str, list[dict]] = {}
        self._running: set[str] = set()
        self._loop_task: asyncio.Task | None = None
        self._stop_event = asyncio.Event()
        self._load()

    # -- Persistence --

    def _load(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if TASKS_FILE.exists():
            try:
                self._tasks = json.loads(TASKS_FILE.read_text())
            except (json.JSONDecodeError, OSError):
                self._tasks = {}
        if HISTORY_FILE.exists():
            try:
                self._history = json.loads(HISTORY_FILE.read_text())
            except (json.JSONDecodeError, OSError):
                self._history = {}

    def _save_tasks(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        TASKS_FILE.write_text(json.dumps(self._tasks, indent=2, default=str))

    def _save_history(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        HISTORY_FILE.write_text(json.dumps(self._history, indent=2, default=str))

    # -- CRUD --

    def create_task(
        self,
        name: str,
        cron: str,
        script_name: str,
        endpoint_path: str,
        params: dict[str, Any] | None = None,
        enabled: bool = True,
    ) -> dict:
        if not croniter.is_valid(cron):
            raise ValueError(f"Invalid cron expression: {cron}")

        if not endpoint_path.startswith("/"):
            endpoint_path = f"/{endpoint_path}"

        ep = script_loader.find_endpoint(script_name, endpoint_path)
        if not ep:
            raise ValueError(f"Endpoint '{endpoint_path}' not found in script '{script_name}'")

        task_id = uuid.uuid4().hex[:12]
        now = datetime.now(timezone.utc).isoformat()
        next_run = croniter(cron, datetime.now(timezone.utc)).get_next(datetime).isoformat()

        task = {
            "id": task_id,
            "name": name,
            "cron": cron,
            "script_name": script_name,
            "endpoint_path": endpoint_path,
            "params": params or {},
            "enabled": enabled,
            "created_at": now,
            "last_run": None,
            "next_run": next_run,
            "last_status": None,
            "last_error": None,
        }
        self._tasks[task_id] = task
        self._save_tasks()
        return task

    def update_task(self, task_id: str, **updates) -> dict:
        task = self._tasks.get(task_id)
        if not task:
            raise KeyError(f"Task '{task_id}' not found")

        allowed = {"name", "cron", "script_name", "endpoint_path", "params", "enabled"}
        for key, value in updates.items():
            if key not in allowed:
                continue
            if key == "cron":
                if not croniter.is_valid(value):
                    raise ValueError(f"Invalid cron expression: {value}")
            if key == "endpoint_path" and not value.startswith("/"):
                value = f"/{value}"
            task[key] = value

        if "cron" in updates:
            task["next_run"] = croniter(task["cron"], datetime.now(timezone.utc)).get_next(datetime).isoformat()

        self._save_tasks()
        return task

    def delete_task(self, task_id: str):
        if task_id not in self._tasks:
            raise KeyError(f"Task '{task_id}' not found")
        del self._tasks[task_id]
        self._history.pop(task_id, None)
        self._save_tasks()
        self._save_history()

    def list_tasks(self) -> list[dict]:
        return list(self._tasks.values())

    def get_task(self, task_id: str) -> dict | None:
        return self._tasks.get(task_id)

    def get_history(self, task_id: str) -> list[dict]:
        return self._history.get(task_id, [])

    # -- Execution --

    async def run_task(self, task_id: str) -> dict:
        task = self._tasks.get(task_id)
        if not task:
            raise KeyError(f"Task '{task_id}' not found")

        if task_id in self._running:
            return {"status": "skipped", "reason": "already running"}

        self._running.add(task_id)
        started = datetime.now(timezone.utc).isoformat()
        try:
            ep = script_loader.find_endpoint(task["script_name"], task["endpoint_path"])
            if not ep:
                raise RuntimeError(f"Endpoint '{task['endpoint_path']}' not found in script '{task['script_name']}'")

            result = ep.handler(**task.get("params", {}))
            if hasattr(result, "__await__"):
                result = await result

            record = {
                "started_at": started,
                "finished_at": datetime.now(timezone.utc).isoformat(),
                "status": "success",
                "result": str(result) if result is not None else None,
                "error": None,
            }
            task["last_status"] = "success"
            task["last_error"] = None
        except Exception as e:
            record = {
                "started_at": started,
                "finished_at": datetime.now(timezone.utc).isoformat(),
                "status": "error",
                "result": None,
                "error": str(e),
            }
            task["last_status"] = "error"
            task["last_error"] = str(e)
        finally:
            self._running.discard(task_id)

        task["last_run"] = started

        # Append history, cap at MAX_HISTORY_PER_TASK
        history = self._history.setdefault(task_id, [])
        history.insert(0, record)
        self._history[task_id] = history[:MAX_HISTORY_PER_TASK]

        self._save_tasks()
        self._save_history()

        # Log event
        from backend.apps.events.event_log import event_log
        started_dt = datetime.fromisoformat(record["started_at"])
        finished_dt = datetime.fromisoformat(record["finished_at"])
        dur = int((finished_dt - started_dt).total_seconds() * 1000)
        level = "success" if record["status"] == "success" else "error"
        summary = f"Task '{task['name']}' {record['status']}"
        event_log.log(
            "task", level, summary,
            detail={"task_id": task_id, "task_name": task["name"], "status": record["status"], "error": record.get("error")},
            duration_ms=dur,
        )

        return record

    # -- Background loop --

    async def start(self):
        self._stop_event.clear()
        # Recompute next_run for all tasks on startup
        now = datetime.now(timezone.utc)
        for task in self._tasks.values():
            if task.get("enabled") and task.get("cron"):
                try:
                    task["next_run"] = croniter(task["cron"], now).get_next(datetime).isoformat()
                except Exception:
                    pass
        self._save_tasks()
        self._loop_task = asyncio.create_task(self._tick_loop())

    async def stop(self):
        self._stop_event.set()
        if self._loop_task:
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass
            self._loop_task = None

    async def _tick_loop(self):
        while not self._stop_event.is_set():
            try:
                now = datetime.now(timezone.utc)
                for task_id, task in list(self._tasks.items()):
                    if not task.get("enabled"):
                        continue
                    next_run_str = task.get("next_run")
                    if not next_run_str:
                        continue
                    next_run = datetime.fromisoformat(next_run_str)
                    if next_run.tzinfo is None:
                        next_run = next_run.replace(tzinfo=timezone.utc)
                    if now >= next_run:
                        # Advance next_run before firing
                        task["next_run"] = croniter(task["cron"], now).get_next(datetime).isoformat()
                        self._save_tasks()
                        asyncio.create_task(self.run_task(task_id))
            except Exception:
                pass
            await asyncio.sleep(TICK_INTERVAL)


task_scheduler = TaskScheduler()
