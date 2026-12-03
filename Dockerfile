FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CITED_RAG_ENVIRONMENT=development

COPY pyproject.toml README.md alembic.ini ./
COPY src ./src
COPY alembic ./alembic

RUN pip install --no-cache-dir . \
    && groupadd --system appuser \
    && useradd --system --gid appuser --home-dir /app --no-create-home --shell /usr/sbin/nologin appuser \
    && mkdir -p /data/objects \
    && chown -R appuser:appuser /app /data

USER appuser

EXPOSE 8000

# This image is also used by the compose worker and migrate services. Compose
# overrides the healthcheck for api and worker; the image check must still be
# safe if it runs: migrate is a one-shot alembic process, and the worker does
# not listen on port 8000.
HEALTHCHECK --interval=5s --timeout=3s --start-period=10s --retries=12 \
    CMD python -c "import os, pathlib, urllib.request; cmd = pathlib.Path('/proc/1/cmdline').read_bytes(); raise SystemExit(0) if b'alembic' in cmd else None; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2) if b'arq' not in cmd else __import__('redis').Redis.from_url(os.environ['CITED_RAG_REDIS_URL']).ping()"

CMD ["uvicorn", "cited_rag.main:app", "--host", "0.0.0.0", "--port", "8000"]
