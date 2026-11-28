"""Unit tests for Argon2id password hashing and the password policy."""

import pytest

from app.core.config import Settings
from app.core.security.passwords import (
    PasswordPolicyError,
    get_password_policy,
    hash_password,
    validate_password_policy,
    verify_and_update_password,
    verify_password,
)


def test_default_policy_matches_settings() -> None:
    settings = Settings(_env_file=None)
    policy = get_password_policy(settings)

    assert policy.min_length == settings.password_min_length
    assert policy.max_length == settings.password_max_length
    assert policy.require_letter is settings.password_require_letter
    assert policy.require_digit is settings.password_require_digit


def test_hash_and_verify_round_trip() -> None:
    password = "CorrectHorseBattery9"
    hashed = hash_password(password)

    assert hashed != password
    assert hashed.startswith("$argon2id$")
    assert verify_password(password, hashed) is True
    assert verify_password("wrong", hashed) is False


def test_same_password_hashes_to_different_values() -> None:
    password = "CorrectHorseBattery9"
    assert hash_password(password) != hash_password(password)


def test_verify_missing_hash_returns_false() -> None:
    assert verify_password("anything", None) is False


def test_verify_malformed_hash_returns_false() -> None:
    assert verify_password("anything", "not-a-real-hash") is False


def test_validate_accepts_policy_compliant_password() -> None:
    validate_password_policy("CorrectHorseBattery9")


@pytest.mark.parametrize(
    "password",
    [
        "short",  # below min length
        "x" * 129,  # above max length
        "123456789012",  # no letter
        "abcdefghijkl",  # no digit
    ],
)
def test_validate_rejects_non_compliant_passwords(password: str) -> None:
    with pytest.raises(PasswordPolicyError):
        validate_password_policy(password)


def test_policy_error_reports_all_violations() -> None:
    with pytest.raises(PasswordPolicyError) as excinfo:
        validate_password_policy("short")

    assert excinfo.value.violations
    assert "at least 12" in excinfo.value.violations[0]


def test_hash_password_enforces_policy() -> None:
    with pytest.raises(PasswordPolicyError):
        hash_password("short")


def test_verify_and_update_returns_valid_without_rehash() -> None:
    password = "CorrectHorseBattery9"
    hashed = hash_password(password)

    valid, updated = verify_and_update_password(password, hashed)

    assert valid is True
    assert updated is None


def test_verify_and_update_rejects_wrong_password() -> None:
    hashed = hash_password("CorrectHorseBattery9")

    valid, updated = verify_and_update_password("wrong", hashed)

    assert valid is False
    assert updated is None


def test_verify_and_update_tolerates_malformed_hash() -> None:
    valid, updated = verify_and_update_password("anything", "garbage")

    assert valid is False
    assert updated is None


def test_custom_policy_is_used_when_provided() -> None:
    settings = Settings(_env_file=None, password_min_length=8, password_require_symbol=True)

    validate_password_policy("ab12$efg", settings)
    with pytest.raises(PasswordPolicyError):
        validate_password_policy("abcdefgh", settings)


def test_password_is_not_trimmed() -> None:
    # Leading/trailing spaces are legitimate characters and must survive.
    password = "  CorrectHorseBattery9  "
    hashed = hash_password(password)

    assert verify_password(password, hashed) is True
    assert verify_password(password.strip(), hashed) is False
