"""In-memory progress registry powering Server-Sent Events.

Each long-running agent job gets a task id. The worker thread publishes
progress; the browser subscribes to ``/api/events/<task_id>``. Completed tasks
are evicted after an hour.
"""

from __future__ import annotations

import json
import threading
import time
import uuid

_LOCK = threading.Lock()
_TASKS: dict[str, dict] = {}
_TTL_SECONDS = 3600


def create_task(user_id: int) -> str:
    task_id = uuid.uuid4().hex
    with _LOCK:
        _evict()
        _TASKS[task_id] = {
            "id": task_id,
            "user_id": user_id,
            "status": "queued",
            "progress": 0,
            "message": "Queued",
            "events": [],
            "created_at": time.time(),
        }
    return task_id


def publish(task_id: str, progress: int, message: str, status: str = "running") -> None:
    with _LOCK:
        task = _TASKS.get(task_id)
        if not task:
            return
        task["progress"] = max(0, min(int(progress), 100))
        task["message"] = message
        task["status"] = status
        task["events"].append(
            {
                "progress": task["progress"],
                "message": message,
                "status": status,
            }
        )


def snapshot(task_id: str) -> dict | None:
    with _LOCK:
        task = _TASKS.get(task_id)
        if not task:
            return None
        return {
            "id": task["id"],
            "status": task["status"],
            "progress": task["progress"],
            "message": task["message"],
        }


def owner_of(task_id: str) -> int | None:
    with _LOCK:
        task = _TASKS.get(task_id)
        return task["user_id"] if task else None


def stream(task_id: str):
    """Yield SSE-formatted events until the task reaches a terminal state."""
    last_index = 0
    deadline = time.time() + 300
    while time.time() < deadline:
        with _LOCK:
            task = _TASKS.get(task_id)
            if not task:
                yield "event: error\ndata: {\"error\": \"Unknown task\"}\n\n"
                return
            pending = task["events"][last_index:]
            last_index = len(task["events"])
            status = task["status"]

        for event in pending:
            yield f"event: progress\ndata: {json.dumps(event)}\n\n"

        if status in {"done", "failed"}:
            yield f"event: {status}\ndata: {json.dumps({'status': status})}\n\n"
            return
        time.sleep(0.4)

    yield "event: timeout\ndata: {\"error\": \"Task did not finish in time\"}\n\n"


def _evict() -> None:
    cutoff = time.time() - _TTL_SECONDS
    for key in [key for key, task in _TASKS.items() if task["created_at"] < cutoff]:
        _TASKS.pop(key, None)
