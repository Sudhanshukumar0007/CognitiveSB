"""Celery application with production-safe defaults (REL-04)."""

from __future__ import annotations

from celery import Celery
from celery.signals import worker_init, worker_process_init

from config import get_settings
from utils.observability import configure_logging, init_sentry


def make_celery() -> Celery:
    settings = get_settings()
    app = Celery("shadowbyte", broker=settings.redis_url, backend=settings.redis_url, include=["tasks"])
    app.conf.update(
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        # Long LLM/embedding jobs: only ack after completion so a crashed worker's job is redelivered,
        # and do not let one worker hoard queued jobs.
        task_acks_late=True,
        task_reject_on_worker_lost=True,
        worker_prefetch_multiplier=1,
        task_soft_time_limit=840,
        task_time_limit=900,
        task_track_started=True,
        result_expires=3600,
        # Fail fast when the broker is down instead of hanging the web request (REL-02).
        broker_connection_timeout=3,
        broker_connection_retry_on_startup=True,
        task_publish_retry_policy={"max_retries": 2, "interval_start": 0, "interval_step": 0.5, "interval_max": 1},
        broker_transport_options={
            "max_retries": 1,
            "interval_start": 0,
            "interval_step": 0.2,
            "socket_connect_timeout": 2,
        },
        # The Redis *result backend* subscribes on every apply_async and has its own
        # retry loop (~20 attempts): without these limits a Redis outage blocked each
        # request for 60s+ instead of failing fast (verified during the fix).
        redis_socket_connect_timeout=2,
        redis_socket_timeout=10,
        result_backend_transport_options={
            "retry_policy": {"timeout": 2.0, "max_retries": 1, "interval_start": 0, "interval_step": 0.2}
        },
        # Recycle worker processes periodically to contain memory growth from ML libraries.
        worker_max_tasks_per_child=50,
        task_always_eager=False,
    )
    return app


celery = make_celery()


@worker_init.connect  # solo/threads pools (e.g. Windows dev) run tasks in the main process
@worker_process_init.connect  # prefork pool: each child process
def _init_worker_process(**_kwargs) -> None:
    settings = get_settings()
    settings.validate()
    configure_logging(settings.log_level, settings.log_json)
    init_sentry(settings.sentry_dsn, settings.app_env, settings.app_version)
    if not settings.is_production:
        # In production migrations run once as a release step (`python -m db migrate`).
        import db

        db.migrate()
