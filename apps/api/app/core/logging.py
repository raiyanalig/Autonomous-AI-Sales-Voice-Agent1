"""Structured JSON logging configuration.

Logs are emitted as one JSON object per line so they can be shipped to a
centralized log platform later without a parser rewrite. Only a small,
explicitly chosen set of extra fields is serialized, so arbitrary values
attached by third-party libraries cannot leak into logs unnoticed.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

from app.core.config import Settings, get_settings
from app.core.request_context import get_request_id

API_LOGGER_NAME = "salespilot.api"

_HANDLER_MARKER = "_salespilot_json_handler"
_EXTRA_FIELDS = ("event", "method", "path", "status_code", "duration_ms")

# Third-party HTTP clients log full request URLs at INFO, including query
# strings that may carry tokens or personal data. Keep them at WARNING so they
# cannot reach the structured log stream during normal operation.
_NOISY_LOGGERS = ("httpx", "httpx2", "httpcore", "httpcore2", "urllib3")


class JsonFormatter(logging.Formatter):
    """Render log records as a single-line JSON object."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(
                record.created, tz=timezone.utc
            ).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        request_id = get_request_id()
        if request_id is not None:
            payload["request_id"] = request_id

        for field in _EXTRA_FIELDS:
            value = record.__dict__.get(field)
            if value is not None:
                payload[field] = value

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging(settings: Settings | None = None) -> None:
    """Configure root logging once, safely repeatable.

    The handler is added only when absent, so importing the application
    repeatedly (tests, reloads, multiple workers sharing a process) cannot
    duplicate output. The level is always synchronized with settings.
    """
    if settings is None:
        settings = get_settings()

    level = logging.getLevelName(settings.log_level)
    if not isinstance(level, int):
        level = logging.INFO

    root = logging.getLogger()
    root.setLevel(level)

    for logger_name in _NOISY_LOGGERS:
        logging.getLogger(logger_name).setLevel(logging.WARNING)

    if not any(getattr(handler, _HANDLER_MARKER, False) for handler in root.handlers):
        handler = logging.StreamHandler(stream=sys.stdout)
        handler.setFormatter(JsonFormatter())
        setattr(handler, _HANDLER_MARKER, True)
        root.addHandler(handler)
