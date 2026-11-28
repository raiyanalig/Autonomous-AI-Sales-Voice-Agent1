"""Integration tests for browser CORS behaviour."""

ALLOWED_ORIGIN = "http://localhost:3000"
ALT_ORIGIN = "http://127.0.0.1:3000"


def test_allowed_origin_receives_cors_headers(client, api_prefix: str) -> None:
    response = client.get(
        f"{api_prefix}/health/live",
        headers={"Origin": ALLOWED_ORIGIN},
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert "x-request-id" in response.headers["access-control-expose-headers"].lower()
    assert "X-Request-ID" in response.headers


def test_alternate_local_origin_is_allowed(client, api_prefix: str) -> None:
    response = client.get(
        f"{api_prefix}/health/live",
        headers={"Origin": ALT_ORIGIN},
    )

    assert response.headers["access-control-allow-origin"] == ALT_ORIGIN


def test_disallowed_origin_is_not_granted_access(client, api_prefix: str) -> None:
    response = client.get(
        f"{api_prefix}/health/live",
        headers={"Origin": "https://evil.example.com"},
    )

    assert "access-control-allow-origin" not in response.headers


def test_credentials_are_enabled_for_allowed_origins(client, api_prefix: str) -> None:
    # Phase 4 cookie authentication requires the browser to send the refresh
    # and CSRF cookies, so credentials are enabled for the explicit allow-list.
    response = client.get(
        f"{api_prefix}/health/live",
        headers={"Origin": ALLOWED_ORIGIN},
    )

    assert response.headers["access-control-allow-credentials"] == "true"


def test_preflight_allows_phase4_methods_and_headers(client, api_prefix: str) -> None:
    response = client.options(
        f"{api_prefix}/health/live",
        headers={
            "Origin": ALLOWED_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "x-request-id, x-csrf-token, authorization",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    for method in ("GET", "POST", "PATCH", "DELETE", "OPTIONS"):
        assert method in response.headers["access-control-allow-methods"]
    allowed_headers = response.headers["access-control-allow-headers"].lower()
    for header in ("x-request-id", "x-csrf-token", "authorization", "content-type"):
        assert header in allowed_headers
    assert "X-Request-ID" in response.headers


def test_preflight_from_disallowed_origin_is_rejected(client, api_prefix: str) -> None:
    response = client.options(
        f"{api_prefix}/health/live",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert "access-control-allow-origin" not in response.headers
