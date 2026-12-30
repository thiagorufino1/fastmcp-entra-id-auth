# syntax=docker/dockerfile:1.7

ARG PYTHON_VERSION=3.12

FROM python:${PYTHON_VERSION}-slim-bookworm AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_ROOT_USER_ACTION=ignore

WORKDIR /build

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY src ./src
ARG PROFILE=base
RUN case "$PROFILE" in \
        base) set -- ;; \
        aws) set -- --extra aws ;; \
        observability) set -- --extra aws --extra telemetry ;; \
        *) exit 1 ;; \
    esac && uv sync --locked --no-dev --no-editable "$@" \
    && uv pip check --python /opt/venv/bin/python

FROM python:${PYTHON_VERSION}-slim-bookworm AS runtime

ARG APP_UID=10001
ARG APP_GID=10001

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONHASHSEED=random \
    MCP_HOST=0.0.0.0 \
    MCP_OAUTH_STORAGE_DIR=/data/oauth \
    PATH="/opt/venv/bin:${PATH}"

RUN groupadd --system --gid ${APP_GID} app \
    && useradd --system --uid ${APP_UID} --gid app --home-dir /app --shell /usr/sbin/nologin app \
    && mkdir -p /data/oauth \
    && chown -R app:app /data

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv

USER app

VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os, socket, sys; port=int(os.getenv('MCP_PORT', '8000')); s=socket.socket(); s.settimeout(3); sys.exit(0 if s.connect_ex(('127.0.0.1', port)) == 0 else 1)"

STOPSIGNAL SIGTERM

CMD ["python", "-m", "mcp_entra_id"]
