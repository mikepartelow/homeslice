# One build, two images: --target backup-tidal or --target sync-tidal-discovery
FROM ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f AS uv

FROM python:3.14-slim-trixie@sha256:f184ac0582d6fbb935f7398493e0e2dc0a378afb0ee0ce9fe9cf42529e419f76 AS python

FROM python AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable

FROM python AS sync-tidal-discovery
COPY --from=build /app/.venv /app/.venv
ENV PYTHONUNBUFFERED=1
USER 65534:65534
ENTRYPOINT ["/app/.venv/bin/sync-tidal-discovery"]

FROM python AS backup-tidal
RUN apt-get update \
    && apt-get install --yes --no-install-recommends git openssh-client \
    && rm -rf /var/lib/apt/lists/*
COPY --from=build /app/.venv /app/.venv
ENV PYTHONUNBUFFERED=1
USER 65534:65534
ENTRYPOINT ["/app/.venv/bin/backup-tidal"]
