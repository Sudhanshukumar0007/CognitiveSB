"""Enqueue background tasks (REL-02, SEC-05).

* Production (EAGER_TASKS=false): tasks MUST go to the Celery worker. If the
  broker is unreachable we raise QueueUnavailable -> HTTP 503, instead of running
  a multi-minute embedding/LLM job inside the web request and hiding the outage.
* Development (EAGER_TASKS=true): if Redis/the worker is not running, the task
  runs inline so the app still works with just `python app.py`.
* Every task id is recorded with its owner so /api/task/<id> can enforce access.
"""

from __future__ import annotations

import logging
import time
from typing import Any

import db
from config import get_settings

log = logging.getLogger(__name__)


class QueueUnavailable(RuntimeError):
    pass


# Dev only: after a broker failure, skip straight to inline execution for a while
# instead of paying the connection timeout on every request.
_BROKER_DOWN_TTL = 30.0
_broker_down_until = 0.0


def enqueue(
    task, *, user_id: str, session_id: str | None, kind: str, args: tuple = (), kwargs: dict[str, Any] | None = None
) -> tuple[str, Any]:
    """Returns (task_id, result). `result` is None when the task was queued."""
    global _broker_down_until
    kwargs = kwargs or {}
    eager_allowed = get_settings().eager_tasks
    if not (eager_allowed and time.monotonic() < _broker_down_until):
        try:
            queued = task.apply_async(args=args, kwargs=kwargs)
            db.record_task(queued.id, user_id, session_id, kind)
            return queued.id, None
        except Exception as exc:
            if not eager_allowed:
                log.error("task queue unavailable for %s: %s", kind, exc)
                raise QueueUnavailable("Background processing is temporarily unavailable") from exc
            _broker_down_until = time.monotonic() + _BROKER_DOWN_TTL
            log.warning("broker unavailable, running %s inline (EAGER_TASKS dev fallback)", kind)

    result = task.apply(args=args, kwargs=kwargs)
    db.record_task(result.id, user_id, session_id, kind)
    return result.id, result.get(propagate=True)
