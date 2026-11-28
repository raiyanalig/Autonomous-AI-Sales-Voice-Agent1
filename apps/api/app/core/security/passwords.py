"""Argon2id password hashing and password policy.

Passwords are hashed with Argon2id through ``pwdlib``; no custom algorithm is
implemented here. The hash includes its own parameters, so the cost can be
raised later without invalidating existing credentials: ``verify_and_update``
re-hashes a valid password when the stored parameters are out of date.

Submitted passwords are never logged. The only failure information returned to
a client is the generic invalid-credentials message.
"""

from __future__ import annotations

from dataclasses import dataclass

from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import Settings, get_settings

# Explicit Argon2id hasher: `PasswordHash.recommended()` also selects Argon2,
# but naming the hasher keeps the choice visible and stable.
_password_hash = PasswordHash((Argon2Hasher(),))

# Hashing a dummy value on every unknown-email login keeps the response time
# close to a real verification, which reduces account-enumeration signal.
_DUMMY_PASSWORD_HASH = _password_hash.hash("salespilot-timing-equalization-value")


class PasswordPolicyError(ValueError):
    """Raised when a submitted password does not satisfy the policy."""

    def __init__(self, violations: list[str]) -> None:
        super().__init__("; ".join(violations))
        self.violations = violations


@dataclass(frozen=True)
class PasswordPolicy:
    """Validated password rules derived from settings."""

    min_length: int
    max_length: int
    require_letter: bool
    require_digit: bool
    require_symbol: bool


def get_password_policy(settings: Settings | None = None) -> PasswordPolicy:
    resolved = settings or get_settings()
    return PasswordPolicy(
        min_length=resolved.password_min_length,
        max_length=resolved.password_max_length,
        require_letter=resolved.password_require_letter,
        require_digit=resolved.password_require_digit,
        require_symbol=resolved.password_require_symbol,
    )


def validate_password_policy(password: str, settings: Settings | None = None) -> None:
    """Raise :class:`PasswordPolicyError` when the password is unacceptable.

    The password is never trimmed: leading and trailing spaces are legitimate
    characters and must not be silently changed between registration and login.
    """
    policy = get_password_policy(settings)
    violations: list[str] = []

    if len(password) < policy.min_length:
        violations.append(f"Password must be at least {policy.min_length} characters long.")
    if len(password) > policy.max_length:
        violations.append(f"Password must be at most {policy.max_length} characters long.")
    if policy.require_letter and not any(character.isalpha() for character in password):
        violations.append("Password must contain at least one letter.")
    if policy.require_digit and not any(character.isdigit() for character in password):
        violations.append("Password must contain at least one number.")
    if policy.require_symbol and not any(not character.isalnum() for character in password):
        violations.append("Password must contain at least one symbol.")

    if violations:
        raise PasswordPolicyError(violations)


def hash_password(password: str, settings: Settings | None = None) -> str:
    """Return an Argon2id hash for the password."""
    validate_password_policy(password, settings)
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    """Verify a password against a stored hash.

    A missing hash still performs a dummy verification so the caller does not
    leak account existence through timing.
    """
    if not password_hash:
        _password_hash.verify(password, _DUMMY_PASSWORD_HASH)
        return False
    try:
        return _password_hash.verify(password, password_hash)
    except Exception:
        # A malformed stored hash is a data problem, not a valid credential.
        return False


def verify_and_update_password(
    password: str,
    password_hash: str,
    settings: Settings | None = None,
) -> tuple[bool, str | None]:
    """Verify a password and return a replacement hash when parameters changed."""
    try:
        valid, updated = _password_hash.verify_and_update(password, password_hash)
    except Exception:
        return False, None
    if not valid:
        return False, None
    if updated is not None:
        validate_password_policy(password, settings)
    return True, updated
