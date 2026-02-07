import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

DATA_DIR = Path(__file__).resolve().parents[3] / "data"
EVENTS_FILE = DATA_DIR / "events.json"
MAX_EVENTS = 500


class EventLog:
    def __init__(self):
        self._events: list[dict] = []
        self._lock = Lock()
        self._load()

    def _load(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if EVENTS_FILE.exists():
            try:
                self._events = json.loads(EVENTS_FILE.read_text())
            except (json.JSONDecodeError, OSError):
                self._events = []

    def _save(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        EVENTS_FILE.write_text(json.dumps(self._events, indent=2, default=str))

    def log(
        self,
        type: str,
        level: str,
        summary: str,
        detail: dict | None = None,
        duration_ms: int | None = None,
    ):
        event = {
            "id": uuid.uuid4().hex[:12],
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "type": type,
            "level": level,
            "summary": summary,
        }
        if detail is not None:
            event["detail"] = detail
        if duration_ms is not None:
            event["duration_ms"] = duration_ms

        with self._lock:
            self._events.insert(0, event)
            self._events = self._events[:MAX_EVENTS]
            self._save()

    def get_events(
        self,
        event_type: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict]:
        with self._lock:
            if event_type:
                filtered = [e for e in self._events if e.get("type") == event_type]
            else:
                filtered = self._events
            return filtered[offset : offset + limit]

    def count(self, event_type: str | None = None) -> int:
        with self._lock:
            if event_type:
                return sum(1 for e in self._events if e.get("type") == event_type)
            return len(self._events)

    def clear(self):
        with self._lock:
            self._events = []
            self._save()


event_log = EventLog()
