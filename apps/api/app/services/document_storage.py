"""Local filesystem storage for original knowledge documents (Phase 9).

There is no object store (MinIO) configured yet, so original files are stored on
a local directory rooted at ``settings.knowledge_storage_dir`` and partitioned
by organization to keep a little physical separation alongside the logical RLS
separation in PostgreSQL. Swapping in an S3-compatible backend later only
requires reimplementing this small interface.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from uuid import UUID

from app.core.config import get_settings


class LocalDocumentStorage:
    """Store and retrieve raw document bytes under the configured root."""

    def __init__(self, root: str | None = None) -> None:
        settings = get_settings()
        self._root = Path(root or settings.knowledge_storage_dir).resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def _path_for(self, organization_id: UUID, object_key: str) -> Path:
        # Stored base name comes from the server (a UUID + extension), never
        # the user-supplied file name, so path traversal is impossible.
        return self._root / str(organization_id) / object_key

    async def save(self, organization_id: UUID, object_key: str, content: bytes) -> None:
        path = self._path_for(organization_id, object_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(path.write_bytes, content)

    async def load(self, organization_id: UUID, object_key: str) -> bytes:
        return await asyncio.to_thread(self._path_for(organization_id, object_key).read_bytes)

    async def delete(self, organization_id: UUID, object_key: str) -> None:
        path = self._path_for(organization_id, object_key)
        await asyncio.to_thread(_safe_unlink, path)

    async def exists(self, organization_id: UUID, object_key: str) -> bool:
        return await asyncio.to_thread(self._path_for(organization_id, object_key).is_file)


def _safe_unlink(path: Path) -> None:
    if path.is_file():
        path.unlink(missing_ok=True)
