from __future__ import annotations

from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi import UploadFile

from cited_rag.adapters.queue.memory import MemoryJobQueue
from cited_rag.adapters.storage.local import LocalObjectStorage
from cited_rag.application.upload import upload_new_document
from cited_rag.domain.enums import DocumentVersionStatus
from cited_rag.domain.exceptions import QueueError
from cited_rag.domain.models.collection import Collection
from cited_rag.domain.models.document import Document, DocumentVersion
from cited_rag.domain.models.ingestion import IngestionJob

MINIMAL_PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def _pdf_upload(payload: bytes, filename: str = "policy.pdf") -> UploadFile:
    return UploadFile(file=BytesIO(payload), filename=filename)


class _Documents:
    def __init__(self) -> None:
        self.rows: dict[UUID, Document] = {}

    async def add(self, document: Document) -> None:
        self.rows[document.id] = document


class _Versions:
    def __init__(self) -> None:
        self.rows: dict[UUID, DocumentVersion] = {}

    async def add(self, version: DocumentVersion) -> None:
        self.rows[version.id] = version

    async def get_by_content_hash(
        self, collection_id: UUID, content_hash: str
    ) -> DocumentVersion | None:
        for version in self.rows.values():
            if (
                version.collection_id == collection_id
                and version.content_hash == content_hash
                and version.ingestion_status is not DocumentVersionStatus.DELETED
            ):
                return version
        return None


class _Jobs:
    def __init__(self) -> None:
        self.rows: dict[UUID, IngestionJob] = {}

    async def add(self, job: IngestionJob) -> None:
        self.rows[job.document_version_id] = job

    async def get_by_version(self, document_version_id: UUID) -> IngestionJob | None:
        return self.rows.get(document_version_id)

    async def save(self, job: IngestionJob) -> None:
        self.rows[job.document_version_id] = job


class _Uow:
    def __init__(self) -> None:
        self.documents = _Documents()
        self.versions = _Versions()
        self.ingestion_jobs = _Jobs()
        self.commits = 0

    async def commit(self) -> None:
        self.commits += 1


@pytest.mark.asyncio
async def test_reupload_enqueues_when_redis_fails_after_commit(tmp_path: Path) -> None:
    """A committed QUEUED version whose wake-up never reached Redis must enqueue on retry."""
    collection = Collection(name="handbooks", owner_id=uuid4())
    storage = LocalObjectStorage(tmp_path)
    queue = MemoryJobQueue()
    uow = _Uow()

    queue.fail_next = True
    with pytest.raises(QueueError, match="redis unavailable"):
        await upload_new_document(
            uow,
            storage,
            queue,
            collection=collection,
            upload=_pdf_upload(MINIMAL_PDF),
            max_bytes=1024 * 1024,
        )

    assert uow.commits == 1
    assert queue.jobs == []
    stored = next(iter(uow.versions.rows.values()))
    assert stored.ingestion_status is DocumentVersionStatus.QUEUED

    result = await upload_new_document(
        uow,
        storage,
        queue,
        collection=collection,
        upload=_pdf_upload(MINIMAL_PDF, filename="copy.pdf"),
        max_bytes=1024 * 1024,
    )

    assert result.status == DocumentVersionStatus.QUEUED.value
    assert result.idempotent is True
    assert result.document_id == stored.document_id
    assert result.document_version_id == stored.id
    assert len(queue.jobs) == 1
    assert queue.jobs[0][0] == stored.id
