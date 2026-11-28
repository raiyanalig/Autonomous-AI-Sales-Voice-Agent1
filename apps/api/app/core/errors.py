"""Domain-level errors that map to HTTP responses.

Services raise these instead of importing FastAPI. The centralized handler in
``app.core.exceptions`` converts them to the standard error envelope, so routes
stay thin and every failure has the same shape.
"""

from __future__ import annotations

from typing import Any


class ServiceError(Exception):
    """Base class for expected, client-safe failures."""

    status_code: int = 400
    default_message: str = "The request could not be processed."

    def __init__(
        self,
        message: str | None = None,
        *,
        details: list[dict[str, Any]] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.message = message or self.default_message
        self.details = details or []
        self.headers = headers or {}
        super().__init__(self.message)


class WeakPasswordError(ServiceError):
    status_code = 422
    default_message = "The password does not meet the security policy."


class InvalidCredentialsError(ServiceError):
    status_code = 401
    default_message = "Invalid email or password."


class EmailAlreadyRegisteredError(ServiceError):
    status_code = 409
    default_message = "An account with this email already exists."


class InvalidRefreshTokenError(ServiceError):
    status_code = 401
    default_message = "Your session has expired. Please sign in again."
    # The refresh cookie is unusable; ask the browser to drop it.
    clear_cookies = True


class SessionRequiredError(ServiceError):
    status_code = 401
    default_message = "Authentication is required."


class MembershipRequiredError(ServiceError):
    status_code = 403
    default_message = "You do not have access to this organization."


class PermissionDeniedError(ServiceError):
    status_code = 403
    default_message = "You do not have permission to perform this action."


class LastOwnerError(ServiceError):
    status_code = 409
    default_message = "An organization must keep at least one active owner."


class MemberNotFoundError(ServiceError):
    status_code = 404
    default_message = "The membership was not found."


class MemberAlreadyExistsError(ServiceError):
    status_code = 409
    default_message = "That user is already a member of this organization."


class UserNotFoundError(ServiceError):
    status_code = 404
    default_message = "No registered user was found with that email."


class OrganizationNotFoundError(ServiceError):
    status_code = 404
    default_message = "The organization was not found."


class InvalidMembershipStateError(ServiceError):
    status_code = 409
    default_message = "The membership cannot be changed in its current state."


class LeadArchivedError(ServiceError):
    status_code = 409
    default_message = "This lead is archived. Restore it before making changes."


class LeadAssignmentError(ServiceError):
    status_code = 422
    default_message = "The selected assignee is not an active member of this organization."


class CRMRelationshipError(ServiceError):
    status_code = 422
    default_message = "A related record does not belong to this organization."


class CRMNotFoundError(ServiceError):
    status_code = 404
    default_message = "The requested record was not found."


class RecordInUseError(ServiceError):
    status_code = 409
    default_message = "This record is still used by other data and cannot be deleted."


class VoiceNotConfiguredError(ServiceError):
    status_code = 503
    default_message = "Voice is not configured on this server."


class RateLimitedError(ServiceError):
    status_code = 429
    default_message = "Too many requests. Please try again later."

    def __init__(self, retry_after: int) -> None:
        super().__init__(headers={"Retry-After": str(max(retry_after, 1))})
        self.retry_after = max(retry_after, 1)
