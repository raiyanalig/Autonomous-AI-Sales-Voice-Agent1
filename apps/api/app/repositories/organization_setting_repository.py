"""Organization setting persistence with a single atomic upsert."""

from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.organization_setting import OrganizationSetting


class OrganizationSettingRepository:
    """Read and write settings scoped to one organization."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert(
        self, *, organization_id: UUID, key: str, value: dict[str, Any]
    ) -> OrganizationSetting:
        insert_statement = pg_insert(OrganizationSetting).values(
            organization_id=organization_id, key=key, value=value
        )
        statement = insert_statement.on_conflict_do_update(
            index_elements=[
                OrganizationSetting.organization_id,
                OrganizationSetting.key,
            ],
            # `excluded` refers to the row proposed by the INSERT; using the
            # Python value here would rebind the original parameter.
            set_={"value": insert_statement.excluded.value, "updated_at": func.now()},
        ).returning(OrganizationSetting)
        result = await self._session.execute(statement)
        return result.scalar_one()

    async def get_by_key(self, *, organization_id: UUID, key: str) -> OrganizationSetting | None:
        result = await self._session.execute(
            select(OrganizationSetting)
            .where(
                OrganizationSetting.organization_id == organization_id,
                OrganizationSetting.key == key,
            )
            .execution_options(populate_existing=True)
        )
        return result.scalar_one_or_none()

    async def list_for_organization(self, organization_id: UUID) -> list[OrganizationSetting]:
        result = await self._session.execute(
            select(OrganizationSetting)
            .where(OrganizationSetting.organization_id == organization_id)
            .order_by(OrganizationSetting.key)
            .execution_options(populate_existing=True)
        )
        return list(result.scalars().all())

    async def delete(self, *, organization_id: UUID, key: str) -> bool:
        result = await self._session.execute(
            delete(OrganizationSetting)
            .where(
                OrganizationSetting.organization_id == organization_id,
                OrganizationSetting.key == key,
            )
            .returning(OrganizationSetting.id)
        )
        return result.scalar_one_or_none() is not None
