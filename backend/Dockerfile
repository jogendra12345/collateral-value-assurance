# PLT-018: the backend image (api today; worker and scheduler later, ADR-0001).
# Base images are pinned by digest. Dependencies come only from uv.lock (SEC-60);
# the project itself is not built or installed, its source is on PYTHONPATH.
FROM ghcr.io/astral-sh/uv:0.13.15@sha256:9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027 AS uv

FROM python:3.12.16-slim-trixie@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14 AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev --no-install-project

FROM python:3.12.16-slim-trixie@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
COPY src /app/src
# DB-003: the one-off `migrate` service runs these.
COPY alembic.ini /app/
COPY migrations /app/migrations
ENV PATH="/app/.venv/bin:$PATH" PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001
EXPOSE 8000
CMD ["python", "-m", "cva.interfaces.http"]
