from __future__ import annotations

import pickle
from pathlib import Path

import pytest
from arq.jobs import DeserializationError, deserialize_job_raw
from arq.worker import get_kwargs

from cited_rag.adapters.queue.arq_redis import ArqJobQueue
from cited_rag.workers.ingestion_worker import WorkerSettings


def _write_marker_and_return_job(target: str) -> dict[str, object]:
    """Pickle ``__reduce__`` target. Must stay importable so ``pickle.loads`` can call it."""
    Path(target).write_text("executed", encoding="utf-8")
    return {
        "t": 1,
        "f": "ingest_document_version",
        "a": ["version", None],
        "k": {},
        "et": 0,
    }


class _PickleJob:
    def __init__(self, target: str) -> None:
        self.target = target

    def __reduce__(self) -> tuple[object, tuple[str]]:
        return (_write_marker_and_return_job, (self.target,))


def _redis_service_block() -> str:
    lines = Path("docker-compose.yml").read_text(encoding="utf-8").splitlines()
    header = "  redis:"
    start = lines.index(header)
    end = len(lines)
    for index in range(start + 1, len(lines)):
        line = lines[index]
        if line.startswith("  ") and not line.startswith("   ") and line.endswith(":"):
            end = index
            break
    return "\n".join(lines[start:end])


def test_worker_deserializer_does_not_run_pickle_jobs(tmp_path: Path) -> None:
    """A pickle job body must not run code when the worker reads the queue."""
    marker = tmp_path / "executed"
    payload = pickle.dumps(_PickleJob(str(marker)))
    deserializer = getattr(WorkerSettings, "job_deserializer", None)
    try:
        deserialize_job_raw(payload, deserializer=deserializer)
    except DeserializationError:
        assert not marker.exists()
    else:
        raise AssertionError(
            "pickle job deserialized successfully; "
            f"marker_exists={marker.exists()} deserializer={deserializer!r}"
        )


def test_worker_settings_uses_json_job_codec() -> None:
    wired = get_kwargs(WorkerSettings)
    serializer = wired.get("job_serializer")
    deserializer = wired.get("job_deserializer")
    assert callable(serializer)
    assert callable(deserializer)
    body = serializer(
        {"t": 1, "f": "ingest_document_version", "a": ["version", None], "k": {}, "et": 7}
    )
    assert isinstance(body, bytes)
    assert body.lstrip().startswith(b"{")
    assert not body.startswith(b"\x80")
    loaded = deserializer(body)
    assert loaded["f"] == "ingest_document_version"
    assert loaded["a"] == ["version", None]
    name, args, kwargs, _job_try, _enqueue_ms = deserialize_job_raw(body, deserializer=deserializer)
    assert name == "ingest_document_version"
    assert list(args) == ["version", None]
    assert kwargs == {}
    with pytest.raises(ValueError):
        deserializer(b"\xff\xfe not utf-8")
    with pytest.raises(ValueError):
        deserializer(b"[]")


@pytest.mark.asyncio
async def test_api_enqueue_pool_uses_worker_json_codec(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, object] = {}

    async def fake_create_pool(*args: object, **kwargs: object) -> object:
        seen["args"] = args
        seen["kwargs"] = kwargs
        return object()

    monkeypatch.setattr("cited_rag.adapters.queue.arq_redis.create_pool", fake_create_pool)
    await ArqJobQueue.from_url("redis://localhost:6379/0")
    kwargs = seen["kwargs"]
    assert isinstance(kwargs, dict)
    serializer = getattr(WorkerSettings, "job_serializer", None)
    deserializer = getattr(WorkerSettings, "job_deserializer", None)
    assert callable(serializer)
    assert callable(deserializer)
    assert kwargs.get("job_serializer") is serializer
    assert kwargs.get("job_deserializer") is deserializer


def test_compose_binds_redis_to_localhost() -> None:
    block = _redis_service_block()
    port_lines = [line.strip() for line in block.splitlines() if "6379" in line]
    assert port_lines == ['- "127.0.0.1:6379:6379"']
