from __future__ import annotations

import re
from pathlib import Path

# Compose interpolates ${VAR:-default} before YAML parsing. Literal environment
# entries ignore the project .env, which is how the API key and hosted generation
# settings fail to reach the api and worker containers.
_SUBSTITUTION = re.compile(
    r"\$\{(?P<name>[A-Za-z_][A-Za-z0-9_]*)(?P<form>:-|-)(?P<default>[^}]*)\}"
    r"|\$\{(?P<bare>[A-Za-z_][A-Za-z0-9_]*)\}"
)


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


def test_compose_passes_dotenv_api_key_and_generation_to_api_and_worker() -> None:
    """A project .env must reach api and worker without rewiring compose DNS."""
    services = _service_environments(Path("docker-compose.yml").read_text(encoding="utf-8"))
    dotenv = {
        "CITED_RAG_API_KEY": "server-secret",
        "CITED_RAG_GENERATION_BACKEND": "openai_compatible",
        "CITED_RAG_GENERATION_API_KEY": "sk-hosted",
        "CITED_RAG_GENERATION_BASE_URL": "https://api.example.test/v1",
        "CITED_RAG_GENERATION_MODEL": "example-model",
        # Copied from .env.example. These are host URLs and must not win inside containers.
        "CITED_RAG_DATABASE_URL": (
            "postgresql+asyncpg://cited_rag:cited_rag@localhost:5433/cited_rag"
        ),
        "CITED_RAG_REDIS_URL": "redis://localhost:6379/0",
        "CITED_RAG_QDRANT_URL": "http://localhost:6333",
        "CITED_RAG_LOCAL_STORAGE_PATH": "./data/objects",
    }
    expected = {
        "CITED_RAG_API_KEY": "server-secret",
        "CITED_RAG_GENERATION_BACKEND": "openai_compatible",
        "CITED_RAG_GENERATION_API_KEY": "sk-hosted",
        "CITED_RAG_GENERATION_BASE_URL": "https://api.example.test/v1",
        "CITED_RAG_GENERATION_MODEL": "example-model",
        "CITED_RAG_DATABASE_URL": (
            "postgresql+asyncpg://cited_rag:cited_rag@postgres:5432/cited_rag"
        ),
        "CITED_RAG_REDIS_URL": "redis://redis:6379/0",
        "CITED_RAG_QDRANT_URL": "http://qdrant:6333",
        "CITED_RAG_LOCAL_STORAGE_PATH": "/data/objects",
    }
    for name in ("api", "worker"):
        resolved = _resolve_compose_env(services[name], dotenv)
        got = {key: resolved.get(key) for key in expected}
        assert got == expected, name


def test_compose_generation_defaults_match_the_documented_local_run() -> None:
    """Unset .env values keep today's demo: placeholder key and the heuristic generator."""
    services = _service_environments(Path("docker-compose.yml").read_text(encoding="utf-8"))
    expected = {
        "CITED_RAG_API_KEY": "replace-me",
        "CITED_RAG_GENERATION_BACKEND": "heuristic",
        "CITED_RAG_GENERATION_BASE_URL": "https://api.openai.com/v1",
        "CITED_RAG_GENERATION_MODEL": "gpt-4o-mini",
        "CITED_RAG_GENERATION_API_KEY": "",
    }
    for name in ("api", "worker"):
        resolved = _resolve_compose_env(services[name], {})
        got = {key: resolved.get(key, "") for key in expected}
        assert got == expected, name


def _service_environments(text: str) -> dict[str, dict[str, str]]:
    services: dict[str, dict[str, str]] = {}
    service: str | None = None
    in_environment = False
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        content = raw.strip()
        if indent == 2 and content.endswith(":") and not content.startswith("-"):
            service = content[:-1]
            in_environment = False
            services.setdefault(service, {})
            continue
        if service is None:
            continue
        if indent == 4 and content == "environment:":
            in_environment = True
            continue
        if in_environment and indent == 6 and ":" in content:
            key, value = content.split(":", 1)
            services[service][key.strip()] = _strip_yaml_scalar(value.strip())
            continue
        if in_environment and indent <= 4:
            in_environment = False
    return services


def _strip_yaml_scalar(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value


def _resolve_compose_env(environment: dict[str, str], dotenv: dict[str, str]) -> dict[str, str]:
    def substitute(value: str) -> str:
        def replace(match: re.Match[str]) -> str:
            name = match.group("name") or match.group("bare")
            raw = dotenv.get(name)
            form = match.group("form")
            default = match.group("default")
            if form == ":-":
                if raw is None or raw == "":
                    return default or ""
                return raw
            if form == "-":
                if raw is None:
                    return default or ""
                return raw
            return raw or ""

        return _SUBSTITUTION.sub(replace, value)

    return {key: substitute(value) for key, value in environment.items()}
