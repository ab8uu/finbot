"""IBlobStore on a local directory (a Docker volume shared by the API and worker).

Writes go to a temporary file first and are then renamed into place, so a
crash mid-write never leaves a truncated blob under a real reference. A
reference may only contain safe path characters, so it can never escape the
root directory.
"""

from __future__ import annotations

import asyncio
import os
import re
import tempfile
from pathlib import Path

from finbot.interfaces.blob_store import BlobNotFoundError

_SAFE_REF = re.compile(r"[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*")


class FilesystemBlobStore:
    """Blobs as files under ``root``; the reference is the relative path."""

    def __init__(self, root: Path) -> None:
        """The root is created on first write."""
        self._root = root

    async def put(self, ref: str, data: bytes) -> None:
        """Write atomically: temporary file, flush to disk, then rename."""
        await asyncio.to_thread(self._write, self._path(ref), data)

    async def get(self, ref: str) -> bytes:
        """Read the whole blob."""
        path = self._path(ref)
        try:
            return await asyncio.to_thread(path.read_bytes)
        except FileNotFoundError as error:
            raise BlobNotFoundError(ref) from error

    async def delete(self, ref: str) -> None:
        """Remove the file; already gone is fine."""
        await asyncio.to_thread(self._path(ref).unlink, missing_ok=True)

    def _path(self, ref: str) -> Path:
        if not _SAFE_REF.fullmatch(ref) or ".." in ref:
            raise ValueError("unsafe blob reference")
        return self._root / ref

    @staticmethod
    def _write(path: Path, data: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
            temporary.write(data)
            temporary.flush()
            os.fsync(temporary.fileno())
        Path(temporary.name).replace(path)
