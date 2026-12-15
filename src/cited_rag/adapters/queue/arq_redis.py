from __future__ import annotations

import json
from typing import Any
from uuid import UUID, uuid4

from arq import ArqRedis
from arq.connections import RedisSettings, create_pool

from cited_rag.domain.exceptions import QueueError

INGEST_FUNCTION_NAME = "ingest_document_version"
CLEANUP_FUNCTION_NAME = "cleanup_deleted_document"


def ingest_job_id(document_version_id: UUID) -> str:
    return f"ingest:{document_version_id}:{uuid4().hex[:8]}"


def json_job_serializer(data: dict[str, Any]) -> bytes:
    """Encode an arq job body as UTF-8 JSON. Tuples become lists."""
    return json.dumps(data, separators=(",", ":")).encode("utf-8")


def json_job_deserializer(raw: bytes) -> dict[str, Any]:
    """Decode a job body. Rejects pickle and any other non-UTF-8 payload."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("job body is not utf-8") from exc
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError("job body is not json") from exc
    if not isinstance(value, dict):
        raise ValueError("job body must be a JSON object")
    parsed: dict[str, Any] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise ValueError("job body must be a JSON object")
        parsed[key] = item
    return parsed


class ArqJobQueue:
    def __init__(self, pool: ArqRedis) -> None:
        self._pool = pool

    @classmethod
    async def from_url(cls, redis_url: str) -> ArqJobQueue:
        try:
            pool = await create_pool(
                RedisSettings.from_dsn(redis_url),
                job_serializer=json_job_serializer,
                job_deserializer=json_job_deserializer,
            )
        except Exception as exc:
            raise QueueError("failed to connect to redis") from exc
        return cls(pool)

    async def enqueue_ingestion(
        self,
        document_version_id: UUID,
        correlation_id: str | None = None,
        *,
        attempt: int | None = None,
    ) -> str:
        job_id = ingest_job_id(document_version_id)
        try:
            job = await self._pool.enqueue_job(
                INGEST_FUNCTION_NAME,
                str(document_version_id),
                correlation_id,
                _job_id=job_id,
            )
        except Exception as exc:
            raise QueueError("failed to enqueue ingestion job") from exc
        if job is None:
            return job_id
        return job.job_id

    async def enqueue_cleanup(
        self,
        document_id: UUID,
        correlation_id: str | None = None,
    ) -> str:
        job_id = f"cleanup:{document_id}:{uuid4().hex[:8]}"
        try:
            job = await self._pool.enqueue_job(
                CLEANUP_FUNCTION_NAME,
                str(document_id),
                correlation_id,
                _job_id=job_id,
            )
        except Exception as exc:
            raise QueueError("failed to enqueue cleanup job") from exc
        if job is None:
            return job_id
        return job.job_id

    async def close(self) -> None:
        aclose = getattr(self._pool, "aclose", None)
        if aclose is not None:
            await aclose()
            return
        await self._pool.close()
