# The scout API. Used by docker compose and by Render.
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_DEV=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Dependencies first, so code changes do not reinstall them.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project

COPY src ./src
RUN uv sync --locked

RUN useradd --create-home scout && mkdir -p /app/data /app/out && chown -R scout /app/data /app/out
USER scout

EXPOSE 8000
CMD ["sh", "-c", "uvicorn --factory scout.api.app:app_factory --host 0.0.0.0 --port ${PORT:-8000}"]
