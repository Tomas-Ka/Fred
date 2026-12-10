# syntax=docker/dockerfile:1

# --------------------- Build stage ---------------------
FROM ghcr.io/astral-sh/uv:0.12.19 AS uv

FROM python:3.13-slim AS builder

COPY --from=uv /uv /uvx /bin/

# Make Python available at the same path as distroless
RUN ln -s /usr/local/bin/python3 /usr/bin/python

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    UV_PYTHON=/usr/bin/python \
    UV_NO_CACHE=1 \
    UV_NO_DEV=1

WORKDIR /app

# Install dependencies first for better layer caching
COPY pyproject.toml uv.lock ./

RUN uv sync --frozen --no-dev --no-install-project

# Copy application
COPY ./*.py ./
COPY ./cogs/*.py ./cogs/

# Install the project itself and set the correct access flags
RUN chmod -R u-w /app/ \
    && chmod -R g=u /app/ \
    && uv sync --frozen --no-dev


# --------------------- Runtime stage ---------------------
FROM gcr.io/distroless/python3-debian13:nonroot AS runtime

LABEL org.opencontainers.image.title="Fred" \
      org.opencontainers.image.description="Discord bot for rolling dice and dealing with scheduling" \
      org.opencontainers.image.vendor="Tomas Kamsäter" \
      org.opencontainers.image.source="https://github.com/Tomas-Ka/Fred" \
      org.opencontainers.image.licenses="MPL-2.0" \
      org.opencontainers.image.documentation="https://github.com/Tomas-Ka/Fred#readme"

LABEL se.kamsater.volumes.mountpoint="/app/db/" \
      se.kamsater.volumes.description="Mount folder with runtime database here."
VOLUME ["/app/db"]

LABEL se.kamsater.env.required="TOKEN" \
      se.kamsater.env.sqlite="DB_FILE" \
      se.kamsater.env.token.description="Discord bot token" \
      se.kamsater.env.sqlite.db_file.description="Database file search path (sane default is db/db.sqlite, if you change this also change mount path"

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app

COPY --from=builder --chown=nonroot:0 /app/*.py /app/
COPY --from=builder --chown=nonroot:0 /app/cogs/*.py /app/cogs/
COPY --from=builder --chown=nonroot:0 /app/.venv/ /app/.venv/
COPY --from=busybox:uclibc bin/busybox /bin/busybox



ENTRYPOINT ["/app/.venv/bin/python"]
CMD ["main.py"]
