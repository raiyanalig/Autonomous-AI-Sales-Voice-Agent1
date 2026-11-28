"""Unit tests for tenant identifier validation and context guards."""

import asyncio
import uuid

import pytest

from app.db.tenant import TenantContextError, parse_tenant_id, set_tenant_context


def test_parse_tenant_id_accepts_uuid_strings() -> None:
    value = uuid.uuid4()

    assert parse_tenant_id(str(value)) == value


@pytest.mark.parametrize("candidate", ["not-a-uuid", "", "1234", None])
def test_parse_tenant_id_rejects_invalid_values(candidate: object) -> None:
    with pytest.raises(TenantContextError):
        parse_tenant_id(candidate)  # type: ignore[arg-type]


def test_set_tenant_context_requires_uuid_instance() -> None:
    class DummySession:
        def in_transaction(self) -> bool:
            return True

    with pytest.raises(TenantContextError):
        asyncio.run(set_tenant_context(DummySession(), "not-a-uuid"))  # type: ignore[arg-type]


def test_set_tenant_context_requires_active_transaction() -> None:
    class DummySession:
        def in_transaction(self) -> bool:
            return False

    with pytest.raises(TenantContextError, match="transaction"):
        asyncio.run(set_tenant_context(DummySession(), uuid.uuid4()))  # type: ignore[arg-type]
