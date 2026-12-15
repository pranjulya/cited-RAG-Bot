from __future__ import annotations

from pathlib import Path


def test_compose_defines_required_services() -> None:
    text = Path("docker-compose.yml").read_text(encoding="utf-8")
    for name in ("postgres", "redis", "qdrant", "migrate", "api", "worker", "web"):
        assert f"{name}:" in text
    assert '"8080:80"' in text
    assert '"5433:5432"' in text
    assert "127.0.0.1:8000/health" in text
    assert "b'arq'" in text


def test_ci_runs_unit_and_integration() -> None:
    text = Path(".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "pytest tests/unit" in text
    assert "pytest tests/integration" in text
    assert "python -m cited_rag.evaluation" in text
    assert "docker compose up" in text
    assert "grep -i healthy" in text
    assert "working-directory: web" in text
    assert "localhost:8080" in text


def test_qdrant_client_is_pinned_to_server_minor() -> None:
    text = Path("pyproject.toml").read_text(encoding="utf-8")
    assert "qdrant-client>=1.13.0,<1.14.0" in text
    compose = Path("docker-compose.yml").read_text(encoding="utf-8")
    assert "qdrant/qdrant:v1.13.6" in compose


def test_readme_documents_bearer_auth() -> None:
    text = Path("README.md").read_text(encoding="utf-8")
    assert "Authorization: Bearer replace-me" in text
    assert "localhost:5433" in text


def _service_block(compose: str, name: str) -> str:
    lines = compose.splitlines()
    header = f"  {name}:"
    start = next((index + 1 for index, line in enumerate(lines) if line == header), None)
    assert start is not None, f"docker-compose.yml has no {name} service"
    body: list[str] = []
    for line in lines[start:]:
        if line.startswith("  ") and not line.startswith("   ") and line.endswith(":"):
            break
        body.append(line)
    return "\n".join(body)


def _mounted_initdb_host(compose: str) -> Path:
    """Host path the postgres service mounts at /docker-entrypoint-initdb.d."""
    marker = "/docker-entrypoint-initdb.d"
    for raw in _service_block(compose, "postgres").splitlines():
        stripped = raw.split("#", 1)[0].strip()
        if not stripped.startswith("- "):
            continue
        spec = stripped[2:].strip().strip('"').strip("'")
        if marker not in spec:
            continue
        source, target, *_rest = spec.split(":")
        target = target.rstrip("/")
        if target == marker or target.startswith(marker + "/"):
            return Path(source)
    raise AssertionError("postgres does not mount an init script into /docker-entrypoint-initdb.d")


def test_compose_init_creates_cited_rag_test() -> None:
    """README integration tests use cited_rag_test; a fresh Compose Postgres must create it."""
    compose = Path("docker-compose.yml").read_text(encoding="utf-8")
    host = _mounted_initdb_host(compose)
    if host.is_dir():
        scripts = sorted(path for path in host.glob("*.sql") if path.is_file())
    elif host.suffix == ".sql":
        scripts = [host]
    else:
        scripts = []
    assert scripts, f"no SQL init script mounted from {host}"
    sql = "\n".join(path.read_text(encoding="utf-8") for path in scripts)
    compact = " ".join(sql.split()).lower()
    assert "create database cited_rag_test" in compact
