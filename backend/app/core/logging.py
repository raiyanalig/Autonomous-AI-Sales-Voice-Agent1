"""Structured logging configuration with request ID correlation."""

import logging
import sys

from app.core.config import settings
from app.utils.request_context import get_request_id


class RequestIDFilter(logging.Filter):
    """Inject the active request ID into every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id()
        return True


def configure_logging() -> logging.Logger:
    """Configure application logging with timestamps, severity, and request IDs."""
    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(RequestIDFilter())
    handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | req=%(request_id)s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(log_level)

    logging.getLogger("uvicorn.access").setLevel(log_level)

    app_logger = logging.getLogger("salespilot")
    app_logger.setLevel(log_level)
    return app_logger


logger = configure_logging()
