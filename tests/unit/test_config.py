from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from cited_rag.adapters.queue.memory import MemoryJobQueue
from cited_rag.config import Settings, get_settings
from cited_rag.main import create_app

_PRODUCTION_DATABASE_URL = "postgresql+asyncpg://cited_rag:cited_rag@localhost:5432/cited_rag"
_PRODUCTION_REDIS_URL = "redis://localhost:6379/0"
_PRODUCTION_QDRANT_URL = "http://localhost:6333"
_PRODUCTION_API_KEY = "not-a-placeholder-" + ("x" * 32)


def test_default_settings_do_not_require_production_secrets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("CITED_RAG_DATABASE_URL", raising=False)
    monkeypatch.delenv("CITED_RAG_REDIS_URL", raising=False)
    get_settings.cache_clear()
    settings = Settings(_env_file=None)
    assert settings.environment in {"development", "test", "production"}
    assert settings.debug is False
    assert settings.database_url is None


def test_unknown_setting_fails_clearly() -> None:
    get_settings.cache_clear()
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        Settings(_env_file=None, not_a_real_setting="oops")  # type: ignore[call-arg]


def test_invalid_environment_fails_clearly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CITED_RAG_ENVIRONMENT", "staging")
    get_settings.cache_clear()
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_production_rejects_placeholder_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CITED_RAG_ENVIRONMENT", "production")
    monkeypatch.setenv("CITED_RAG_API_KEY", "replace-me")
    get_settings.cache_clear()
    with pytest.raises(ValidationError, match="CITED_RAG_API_KEY"):
        Settings(_env_file=None)


def test_production_disables_debug(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CITED_RAG_ENVIRONMENT", "production")
    monkeypatch.setenv("CITED_RAG_API_KEY", _PRODUCTION_API_KEY)
    monkeypatch.setenv("CITED_RAG_DEBUG", "true")
    monkeypatch.setenv(
        "CITED_RAG_DATABASE_URL",
        "postgresql+asyncpg://cited_rag:cited_rag@localhost:5432/cited_rag",
    )
    monkeypatch.setenv("CITED_RAG_REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("CITED_RAG_QDRANT_URL", "http://localhost:6333")
    monkeypatch.setenv("CITED_RAG_CORS_ALLOW_ORIGINS", "https://app.example.com")
    get_settings.cache_clear()
    settings = Settings(_env_file=None)
    assert settings.debug is False
    assert settings.api_key is not None
    assert "not-a-placeholder" not in repr(settings)


def test_sparse_encoder_identity_follows_backend() -> None:
    get_settings.cache_clear()
    lexical = Settings(_env_file=None, sparse_encoder_backend="lexical")
    assert lexical.sparse_encoder_name == "lexical_tf_v1"
    assert lexical.sparse_encoder_version == "v1"
    bm42 = Settings(
        _env_file=None,
        sparse_encoder_backend="bm42",
        sparse_encoder_name="lexical_tf_v1",
        sparse_encoder_version="v1",
    )
    assert bm42.sparse_encoder_name == "fastembed-bm42"
    assert bm42.sparse_encoder_version == "Qdrant/bm42-all-minilm-l6-v2-attentions"


def test_rrf_settings_have_positive_defaults() -> None:
    get_settings.cache_clear()
    settings = Settings(_env_file=None)
    assert settings.rrf_k == 60
    assert settings.fused_top_k == 20


def test_hosted_generation_settings_are_server_side() -> None:
    settings = Settings(
        _env_file=None,
        generation_backend="openai_compatible",
        generation_base_url="http://localhost:9000/v1",
        generation_model="demo-model",
        generation_api_key="server-only-key",
    )
    assert settings.generation_backend == "openai_compatible"
    assert settings.generation_model == "demo-model"
    assert settings.generation_api_key is not None


def test_jev_shadow_is_disabled_by_default() -> None:
    settings = Settings(_env_file=None)
    assert settings.jev_shadow_enabled is False
    assert settings.jev_model == "typesafe/jev-1.13"
    assert settings.jev_api_key is None


def test_enabled_jev_shadow_requires_a_real_key() -> None:
    with pytest.raises(ValidationError, match="JEV_API_KEY"):
        Settings(_env_file=None, jev_shadow_enabled=True)


def test_jev_shadow_settings_are_server_side() -> None:
    settings = Settings(
        _env_file=None,
        jev_shadow_enabled=True,
        jev_base_url="http://localhost:9000",
        jev_model="typesafe/jev-1.13",
        jev_api_key="server-only-key",
        jev_timeout_seconds=1.5,
    )
    assert settings.jev_shadow_enabled is True
    assert settings.jev_base_url == "http://localhost:9000"
    assert settings.jev_timeout_seconds == 1.5
    assert "server-only-key" not in repr(settings)


def test_chunk_overlap_must_be_smaller_than_target() -> None:
    get_settings.cache_clear()
    with pytest.raises(ValidationError, match="CHUNK_OVERLAP"):
        Settings(_env_file=None, chunk_target_chars=100, chunk_overlap_chars=100)


def test_production_requires_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CITED_RAG_ENVIRONMENT", "production")
    monkeypatch.setenv("CITED_RAG_API_KEY", _PRODUCTION_API_KEY)
    monkeypatch.delenv("CITED_RAG_DATABASE_URL", raising=False)
    monkeypatch.delenv("CITED_RAG_REDIS_URL", raising=False)
    get_settings.cache_clear()
    with pytest.raises(ValidationError, match="CITED_RAG_DATABASE_URL"):
        Settings(_env_file=None)


def test_production_rejects_wildcard_cors(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CITED_RAG_ENVIRONMENT", "production")
    monkeypatch.setenv("CITED_RAG_API_KEY", _PRODUCTION_API_KEY)
    monkeypatch.setenv(
        "CITED_RAG_DATABASE_URL",
        "postgresql+asyncpg://cited_rag:cited_rag@localhost:5432/cited_rag",
    )
    monkeypatch.setenv("CITED_RAG_REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("CITED_RAG_QDRANT_URL", "http://localhost:6333")
    monkeypatch.setenv("CITED_RAG_CORS_ALLOW_ORIGINS", "*")
    get_settings.cache_clear()
    with pytest.raises(ValidationError, match="CITED_RAG_CORS_ALLOW_ORIGINS"):
        Settings(_env_file=None)


def test_production_allows_cors_disabled() -> None:
    get_settings.cache_clear()
    settings = Settings(
        _env_file=None,
        environment="production",
        api_key=_PRODUCTION_API_KEY,
        database_url="postgresql+asyncpg://cited_rag:cited_rag@localhost:5432/cited_rag",
        redis_url="redis://localhost:6379/0",
        qdrant_url="http://localhost:6333",
        cors_allow_origins="",
    )
    assert settings.cors_allow_origins == ""


def _production_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "environment": "production",
        "api_key": _PRODUCTION_API_KEY,
        "database_url": _PRODUCTION_DATABASE_URL,
        "redis_url": _PRODUCTION_REDIS_URL,
        "qdrant_url": _PRODUCTION_QDRANT_URL,
        "cors_allow_origins": "",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


@pytest.mark.parametrize("api_key", ["Replace-me", "REPLACE-ME", "Replace-Me"])
def test_production_rejects_api_key_placeholder_case_variants(api_key: str) -> None:
    with pytest.raises(ValidationError, match="CITED_RAG_API_KEY"):
        _production_settings(api_key=api_key)


@pytest.mark.parametrize("api_key", ["a", "b" * 31])
def test_production_rejects_short_api_key(api_key: str) -> None:
    with pytest.raises(ValidationError, match="CITED_RAG_API_KEY"):
        _production_settings(api_key=api_key, cors_allow_origins="")


@pytest.mark.parametrize("generation_api_key", ["replace-me", "Replace-me", "a"])
def test_production_rejects_placeholder_generation_api_key(generation_api_key: str) -> None:
    with pytest.raises(ValidationError, match="CITED_RAG_GENERATION_API_KEY"):
        _production_settings(
            generation_backend="openai_compatible",
            generation_api_key=generation_api_key,
        )


def test_production_allows_hosted_generation_with_explicit_origins() -> None:
    settings = _production_settings(
        cors_allow_origins="https://app.example.com, https://admin.example.com",
        generation_backend="openai_compatible",
        generation_api_key="g" * 32,
    )
    assert settings.generation_backend == "openai_compatible"
    assert settings.generation_api_key is not None
    assert "g" * 32 not in repr(settings)


def test_production_rejects_star_inside_cors_origin_list() -> None:
    with pytest.raises(ValidationError, match="CITED_RAG_CORS_ALLOW_ORIGINS"):
        _production_settings(cors_allow_origins="https://app.example.com,*")


def test_production_cors_list_containing_star_does_not_allow_all_origins(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _memory_queue(_redis_url: str) -> MemoryJobQueue:
        return MemoryJobQueue()

    monkeypatch.setattr("cited_rag.main.ArqJobQueue.from_url", _memory_queue)
    # Production must refuse this list. If validation lets it through, Starlette
    # treats any allow-list that contains "*" as every origin.
    try:
        settings = _production_settings(cors_allow_origins="https://app.example.com,*")
    except ValidationError as exc:
        assert "CITED_RAG_CORS_ALLOW_ORIGINS" in str(exc)
        return

    with TestClient(create_app(settings)) as client:
        response = client.get("/health", headers={"Origin": "https://evil.example"})
    assert response.headers.get("access-control-allow-origin") != "*"


def test_production_requires_qdrant_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CITED_RAG_ENVIRONMENT", "production")
    monkeypatch.setenv("CITED_RAG_API_KEY", _PRODUCTION_API_KEY)
    monkeypatch.setenv(
        "CITED_RAG_DATABASE_URL",
        "postgresql+asyncpg://cited_rag:cited_rag@localhost:5432/cited_rag",
    )
    monkeypatch.setenv("CITED_RAG_REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.delenv("CITED_RAG_QDRANT_URL", raising=False)
    get_settings.cache_clear()
    with pytest.raises(ValidationError, match="CITED_RAG_QDRANT_URL"):
        Settings(_env_file=None)
