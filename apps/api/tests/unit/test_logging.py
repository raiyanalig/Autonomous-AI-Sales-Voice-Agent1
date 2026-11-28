"""Unit tests for structured JSON logging and log redaction."""

import io
import json
import logging

from app.core.config import Settings
from app.core.logging import API_LOGGER_NAME, JsonFormatter, configure_logging
from app.core.request_context import reset_request_id, set_request_id


def _parse_lines(stream: io.StringIO) -> list[dict]:
    return [json.loads(line) for line in stream.getvalue().splitlines() if line.strip()]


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


def test_noisy_http_loggers_are_suppressed() -> None:
    configure_logging(Settings(_env_file=None))

    for name in ("httpx", "httpx2", "httpcore", "urllib3"):
        assert logging.getLogger(name).level == logging.WARNING


def test_configure_logging_does_not_duplicate_handlers() -> None:
    root = logging.getLogger()

    def json_handler_count() -> int:
        return sum(1 for handler in root.handlers if isinstance(handler.formatter, JsonFormatter))

    configure_logging()
    initial_count = json_handler_count()

    configure_logging()
    configure_logging()

    assert json_handler_count() == initial_count
    assert initial_count >= 1


def test_request_lifecycle_is_logged_once(client, json_log_capture) -> None:
    client.get("/", headers={"X-Request-ID": "log-req-0099"})

    records = _parse_lines(json_log_capture)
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


def test_sensitive_headers_are_not_logged(client, json_log_capture) -> None:
    client.get(
        "/",
        headers={
            "Authorization": "Bearer super-secret-token",
            "Cookie": "session=secret-cookie-value",
        },
    )

    output = json_log_capture.getvalue().lower()
    assert "super-secret-token" not in output
    assert "secret-cookie-value" not in output
    assert "authorization" not in output
    assert "cookie" not in output


def test_query_parameters_are_not_logged(client, json_log_capture) -> None:
    client.get("/?api_key=secret-query-value&email=person@example.com")

    output = json_log_capture.getvalue()
    assert "secret-query-value" not in output
    assert "person@example.com" not in output


def test_end_to_end_log_lines_are_valid_json(client, json_log_capture) -> None:
    client.get("/api/v1/health/live")

    records = _parse_lines(json_log_capture)
    assert records
    assert all({"timestamp", "level", "logger", "message"} <= set(record) for record in records)
