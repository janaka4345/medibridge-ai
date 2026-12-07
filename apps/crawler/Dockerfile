# syntax=docker/dockerfile:1.7

FROM python:3.11-slim-trixie@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34 AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

RUN pip install --no-cache-dir uv==0.6.14

COPY pyproject.toml uv.lock ./
COPY src ./src

RUN uv sync --frozen --no-dev

FROM python:3.11-slim-trixie@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34 AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH="/app/src"

WORKDIR /app

RUN groupadd --gid 10001 crawler && \
    useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin crawler

COPY --from=builder --chown=10001:10001 /app/.venv /app/.venv
COPY --chown=10001:10001 src ./src
COPY --chown=10001:10001 fixtures ./fixtures
COPY --chown=10001:10001 certs ./certs
COPY --chown=10001:10001 scrapy.cfg ./scrapy.cfg

USER 10001:10001

CMD ["celery", "-A", "crawler.celery_app:celery_app", "worker", "--loglevel=info", "--concurrency=1", "--max-tasks-per-child=1"]
