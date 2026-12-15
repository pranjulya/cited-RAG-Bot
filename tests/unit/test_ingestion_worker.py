from __future__ import annotations

import importlib
import os
from pathlib import Path

from arq.connections import RedisSettings

from cited_rag.config import get_settings
from cited_rag.workers import ingestion_worker

_DOTENV_REDIS_URL = "redis://worker:s3cret@redis.internal:6379/3"


def test_worker_redis_settings_follow_dotenv(tmp_path: Path) -> None:
    """A Redis URL that exists only in `.env` must be the worker broker DSN.

    The API reads `CITED_RAG_REDIS_URL` through settings (which loads `.env`).
    The worker must use that same URL, not only the process environment.
    """
    (tmp_path / ".env").write_text(
        f"CITED_RAG_REDIS_URL={_DOTENV_REDIS_URL}\n",
        encoding="utf-8",
    )
    previous_url = os.environ.pop("CITED_RAG_REDIS_URL", None)
    previous_cwd = Path.cwd()
    try:
        os.chdir(tmp_path)
        get_settings.cache_clear()
        reloaded = importlib.reload(ingestion_worker)
        settings = get_settings()
        assert settings.redis_url == _DOTENV_REDIS_URL
        expected = RedisSettings.from_dsn(settings.redis_url)
        actual = reloaded.WorkerSettings.redis_settings
        assert actual.host == expected.host
        assert actual.port == expected.port
        assert actual.database == expected.database
        assert actual.username == expected.username
        assert actual.password == expected.password
    finally:
        os.chdir(previous_cwd)
        if previous_url is None:
            os.environ.pop("CITED_RAG_REDIS_URL", None)
        else:
            os.environ["CITED_RAG_REDIS_URL"] = previous_url
        get_settings.cache_clear()
        importlib.reload(ingestion_worker)
        get_settings.cache_clear()
