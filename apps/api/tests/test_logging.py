"""Tests for structured JSON logging."""

import io
import json
import logging

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.logging import API_LOGGER_NAME, JsonFormatter, configure_logging
from app.core.request_context import reset_request_id, set_request_id
from app.main import app

client = TestClient(app)


def _attach_root_capture() -> tuple[logging.Handler, io.StringIO]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    handler.setLevel(logging.DEBUG)
    logging.getLogger().addHandler(handler)
    return handler, stream


def _detach_root_capture(handler: logging.Handler) -> None:
    logging.getLogger().removeHandler(handler)


def _parse_lines(stream: io.StringIO) -> list[dict]:
    return [
        json.loads(line) for line in stream.getvalue().splitlines() if line.strip()
    ]


def _emit(message: str, *, exc_info: bool = False) -> dict:
    logger = logging.getLogger("tests.logging")
    logger.propagate = False
    logger.setLevel(logging.DEBUG)
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    try:
        if exc_info:
            try:
                raise ValueError("boom")
            except ValueError:
                logger.exception(message)
        else:
            logger.info(message)
    finally:
        logger.removeHandler(handler)
    return json.loads(stream.getvalue())


def test_formatter_produces_valid_json_with_expected_fields() -> None:
    payload = _emit("Something happened")

    assert payload["level"] == "INFO"
    assert payload["logger"] == "tests.logging"
    assert payload["message"] == "Something happened"
    assert payload["timestamp"].endswith("Z")
    assert "exception" not in payload


def test_request_id_is_included_when_available() -> None:
    token = set_request_id("log-req-0001")
    try:
        payload = _emit("With context")
    finally:
        reset_request_id(token)

    assert payload["request_id"] == "log-req-0001"


def test_exception_information_is_included() -> None:
    payload = _emit("Unhandled exception", exc_info=True)

    assert "ValueError" in payload["exception"]
    assert "boom" in payload["exception"]


def test_configured_log_level_is_respected() -> None:
    root = logging.getLogger()
    original_level = root.level
    try:
        configure_logging(Settings(_env_file=None, log_level="WARNING"))

        assert root.level == logging.WARNING
        assert not logging.getLogger(API_LOGGER_NAME).isEnabledFor(logging.INFO)
    finally:
        root.setLevel(original_level)


def test_configure_logging_does_not_duplicate_handlers() -> None:
    root = logging.getLogger()

    def json_handler_count() -> int:
        return sum(
            1 for handler in root.handlers if isinstance(handler.formatter, JsonFormatter)
        )

    configure_logging()
    initial_count = json_handler_count()

    configure_logging()
    configure_logging()

    assert json_handler_count() == initial_count
    assert initial_count >= 1


def test_request_lifecycle_is_logged_once() -> None:
    handler, stream = _attach_root_capture()
    try:
        client.get("/", headers={"X-Request-ID": "log-req-0099"})
    finally:
        _detach_root_capture(handler)

    records = _parse_lines(stream)
    started = [item for item in records if item.get("event") == "request.started"]
    completed = [item for item in records if item.get("event") == "request.completed"]

    assert len(started) == 1
    assert len(completed) == 1

    record = completed[0]
    assert record["request_id"] == "log-req-0099"
    assert record["method"] == "GET"
    assert record["path"] == "/"
    assert record["status_code"] == 200
    assert isinstance(record["duration_ms"], (int, float))


def test_sensitive_headers_are_not_logged() -> None:
    handler, stream = _attach_root_capture()
    try:
        client.get(
            "/",
            headers={
                "Authorization": "Bearer super-secret-token",
                "Cookie": "session=secret-cookie-value",
            },
        )
    finally:
        _detach_root_capture(handler)

    output = stream.getvalue().lower()
    assert "super-secret-token" not in output
    assert "secret-cookie-value" not in output
    assert "authorization" not in output
    assert "cookie" not in output


def test_query_parameters_are_not_logged() -> None:
    handler, stream = _attach_root_capture()
    try:
        client.get("/?api_key=secret-query-value&email=person@example.com")
    finally:
        _detach_root_capture(handler)

    output = stream.getvalue()
    assert "secret-query-value" not in output
    assert "person@example.com" not in output


def test_end_to_end_log_lines_are_valid_json() -> None:
    handler, stream = _attach_root_capture()
    try:
        client.get("/api/v1/health/live")
    finally:
        _detach_root_capture(handler)

    records = _parse_lines(stream)
    assert records
    assert all({"timestamp", "level", "logger", "message"} <= set(record) for record in records)
