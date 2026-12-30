# syntax=docker/dockerfile:1
# Pritisk: one process, one SQLite file in /data. See docs/deployment.md.

FROM ghcr.io/astral-sh/uv:0.12.23 AS uv

FROM python:3.13-slim AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv
WORKDIR /app

# Dependencies first, so a code change does not reinstall them.
COPY pyproject.toml uv.lock README.md LICENSE ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project

COPY manage.py ./
COPY src ./src
COPY docker ./docker
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev

# Production settings demand these; only this step sees the values.
RUN PRITISK_SECRET_KEY=collectstatic PRITISK_ALLOWED_HOSTS=localhost \
    DJANGO_SETTINGS_MODULE=pritisk.settings.prod \
    /app/.venv/bin/python manage.py collectstatic --no-input

FROM python:3.13-slim
ARG PRITISK_RELEASE=dev
RUN groupadd --system --gid 10001 pritisk \
    && useradd --system --uid 10001 --gid pritisk --no-create-home pritisk \
    && mkdir /data && chown pritisk:pritisk /data
COPY --from=build /app /app
WORKDIR /app
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=pritisk.settings.prod \
    PRITISK_DB_PATH=/data/db.sqlite3 \
    PRITISK_RELEASE=$PRITISK_RELEASE
USER pritisk
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --start-interval=2s \
    --retries=3 \
    CMD ["python", "-c", "import sys, urllib.request; sys.exit(urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4).status != 200)"]
ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["serve"]
