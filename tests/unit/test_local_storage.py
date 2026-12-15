from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from cited_rag.adapters.storage.local import LocalObjectStorage
from cited_rag.domain.exceptions import StorageError
from cited_rag.ports.object_storage import key_from_storage_uri, source_pdf_key


async def _chunks(*parts: bytes) -> AsyncIterator[bytes]:
    for part in parts:
        yield part


@pytest.mark.asyncio
async def test_put_get_delete_round_trip(tmp_path: Path) -> None:
    storage = LocalObjectStorage(tmp_path)
    key = "collections/c/documents/d/versions/v/source.pdf"
    uri = await storage.put(key, _chunks(b"%PDF", b"-1.4"))
    assert uri == f"local://{key}"
    assert await storage.get(key) == b"%PDF-1.4"
    await storage.delete(key)
    with pytest.raises(StorageError):
        await storage.get(key)


def test_source_pdf_key_layout() -> None:
    from uuid import UUID

    key = source_pdf_key(
        collection_id=UUID("11111111-1111-1111-1111-111111111111"),
        document_id=UUID("22222222-2222-2222-2222-222222222222"),
        version_id=UUID("33333333-3333-3333-3333-333333333333"),
    )
    assert key == (
        "collections/11111111-1111-1111-1111-111111111111/"
        "documents/22222222-2222-2222-2222-222222222222/"
        "versions/33333333-3333-3333-3333-333333333333/source.pdf"
    )


def test_key_from_local_storage_uri() -> None:
    key = (
        "collections/11111111-1111-1111-1111-111111111111/"
        "documents/22222222-2222-2222-2222-222222222222/"
        "versions/33333333-3333-3333-3333-333333333333/source.pdf"
    )
    assert key_from_storage_uri(f"local://{key}") == key
    with pytest.raises(ValueError):
        key_from_storage_uri("s3://bucket/key")


@pytest.mark.asyncio
async def test_dotdot_key_cannot_escape_storage_root(tmp_path: Path) -> None:
    root = tmp_path / "nested" / "root"
    outside = tmp_path / "outside.txt"
    outside.write_bytes(b"secret-sibling")
    storage = LocalObjectStorage(root)

    with pytest.raises(StorageError):
        await storage.put("../../outside.txt", _chunks(b"escaped-bytes"))
    assert outside.read_bytes() == b"secret-sibling"
    assert not (tmp_path / "nested" / "outside.txt").exists()

    with pytest.raises(StorageError):
        await storage.get("../../outside.txt")
    assert outside.read_bytes() == b"secret-sibling"

    with pytest.raises(StorageError):
        await storage.delete("../../outside.txt")
    assert outside.read_bytes() == b"secret-sibling"


@pytest.mark.asyncio
async def test_absolute_key_cannot_escape_storage_root(tmp_path: Path) -> None:
    root = tmp_path / "nested" / "root"
    outside = tmp_path / "abs-outside.txt"
    outside.write_bytes(b"secret-sibling")
    storage = LocalObjectStorage(root)

    with pytest.raises(StorageError):
        await storage.put("/../../abs-outside.txt", _chunks(b"escaped-bytes"))
    assert outside.read_bytes() == b"secret-sibling"

    with pytest.raises(StorageError):
        await storage.get("/../../abs-outside.txt")
    assert outside.read_bytes() == b"secret-sibling"

    planted = tmp_path / "planted.txt"
    with pytest.raises(StorageError):
        await storage.put(str(planted), _chunks(b"escaped-bytes"))
    assert not planted.exists()

    with pytest.raises(StorageError):
        await storage.put("nested/../inside.pdf", _chunks(b"escaped-bytes"))
    assert not (root / "inside.pdf").exists()


@pytest.mark.asyncio
async def test_symlink_key_cannot_escape_storage_root(tmp_path: Path) -> None:
    root = tmp_path / "nested" / "root"
    outside = tmp_path / "outside-dir"
    outside.mkdir()
    secret = outside / "secret.txt"
    secret.write_bytes(b"secret-sibling")
    storage = LocalObjectStorage(root)
    (root / "link").symlink_to(outside, target_is_directory=True)

    with pytest.raises(StorageError):
        await storage.get("link/secret.txt")
    assert secret.read_bytes() == b"secret-sibling"

    with pytest.raises(StorageError):
        await storage.put("link/planted.txt", _chunks(b"escaped-bytes"))
    assert not (outside / "planted.txt").exists()

    with pytest.raises(StorageError):
        await storage.delete("link/secret.txt")
    assert secret.read_bytes() == b"secret-sibling"


def test_key_from_storage_uri_rejects_parent_and_absolute_keys() -> None:
    with pytest.raises(ValueError):
        key_from_storage_uri("local://../../etc/passwd")
    with pytest.raises(ValueError):
        key_from_storage_uri("local:///etc/passwd")
    with pytest.raises(ValueError):
        key_from_storage_uri("local://collections/../source.pdf")
