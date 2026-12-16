"""Logging, request correlation, error tracking and LLM usage metrics."""

from __future__ import annotations

import contextvars
import json
import logging
import logging.config
import time
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler

request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")

_configured = False


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created)),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
        }
        for key in ("task_id", "session_id", "user_id", "tokens_in", "tokens_out", "model", "latency_ms"):
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: str = "INFO", json_output: bool = False) -> None:
    global _configured
    if _configured:
        return
    formatter = "json" if json_output else "plain"
    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "filters": {"request_id": {"()": RequestIdFilter}},
            "formatters": {
                "plain": {"format": "%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s"},
                "json": {"()": JsonFormatter},
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": formatter,
                    "filters": ["request_id"],
                }
            },
            "root": {"level": level, "handlers": ["console"]},
            "loggers": {
                # Third-party libraries are noisy at INFO.
                "httpx": {"level": "WARNING"},
                "sentence_transformers": {"level": "WARNING"},
                "faiss": {"level": "WARNING"},
            },
        }
    )
    _configured = True


def init_sentry(dsn: str, environment: str, release: str) -> None:
    """Initialise Sentry if a DSN is configured and the SDK is installed."""
    if not dsn:
        return
    try:
        import sentry_sdk
    except ImportError:  # pragma: no cover - optional dependency
        logging.getLogger(__name__).warning("SENTRY_DSN set but sentry-sdk is not installed")
        return
    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        release=release,
        traces_sample_rate=0.0,
        send_default_pii=False,  # never ship user documents / emails to the error tracker
    )


class UsageLoggingHandler(BaseCallbackHandler):
    """Logs token usage and latency for every LLM call (cost/latency metrics)."""

    def __init__(self, purpose: str):
        self.purpose = purpose
        self._started: dict[Any, float] = {}
        self._log = logging.getLogger("llm.usage")

    def on_chat_model_start(self, serialized, messages, *, run_id, **kwargs):  # noqa: ANN001
        self._started[run_id] = time.perf_counter()

    def on_llm_start(self, serialized, prompts, *, run_id, **kwargs):  # noqa: ANN001
        self._started[run_id] = time.perf_counter()

    def on_llm_end(self, response, *, run_id, **kwargs):  # noqa: ANN001
        started = self._started.pop(run_id, None)
        latency_ms = int((time.perf_counter() - started) * 1000) if started else None
        usage: dict[str, Any] = {}
        try:
            gen = response.generations[0][0]
            meta = getattr(getattr(gen, "message", None), "usage_metadata", None) or {}
            usage = {"tokens_in": meta.get("input_tokens"), "tokens_out": meta.get("output_tokens")}
        except (IndexError, AttributeError):
            pass
        if not usage.get("tokens_in"):
            token_usage = (response.llm_output or {}).get("token_usage", {}) if response.llm_output else {}
            usage = {
                "tokens_in": token_usage.get("prompt_tokens"),
                "tokens_out": token_usage.get("completion_tokens"),
            }
        self._log.info(
            "llm_call purpose=%s latency_ms=%s tokens_in=%s tokens_out=%s",
            self.purpose,
            latency_ms,
            usage.get("tokens_in"),
            usage.get("tokens_out"),
            extra={"latency_ms": latency_ms, **usage},
        )
