"""The blob store on a temporary directory."""

from __future__ import annotations

from pathlib import Path

import pytest

from finbot.infrastructure.storage.filesystem_blob_store import FilesystemBlobStore
from finbot.interfaces.blob_store import BlobNotFoundError

REF = "documents/0f8fad5b/original"


@pytest.fixture
def store(tmp_path: Path) -> FilesystemBlobStore:
    return FilesystemBlobStore(tmp_path / "blobs")


async def test_stored_bytes_read_back(store: FilesystemBlobStore) -> None:
    await store.put(REF, b"ciphertext")

    assert await store.get(REF) == b"ciphertext"


async def test_putting_again_replaces_the_blob(store: FilesystemBlobStore) -> None:
    await store.put(REF, b"first")

    await store.put(REF, b"second")

    assert await store.get(REF) == b"second"


async def test_a_deleted_blob_is_gone(store: FilesystemBlobStore) -> None:
    await store.put(REF, b"ciphertext")

    await store.delete(REF)

    with pytest.raises(BlobNotFoundError):
        await store.get(REF)


async def test_deleting_twice_is_not_an_error(store: FilesystemBlobStore) -> None:
    await store.delete(REF)


async def test_no_temporary_files_are_left_behind(
    store: FilesystemBlobStore, tmp_path: Path
) -> None:
    await store.put(REF, b"ciphertext")

    files = [path.name for path in (tmp_path / "blobs").rglob("*") if path.is_file()]
    assert files == ["original"]


@pytest.mark.parametrize("ref", ["../escape", "documents/../../escape", "/absolute", "UPPER", ""])
async def test_unsafe_references_are_refused(store: FilesystemBlobStore, ref: str) -> None:
    with pytest.raises(ValueError, match="unsafe"):
        await store.put(ref, b"x")
