# SYN-001, SYN-007: the generator with Pango, which WeasyPrint needs. Never a
# production image (ADR-0010). Settings are mounted at /repo/config (read-only).
#   test:      docker build --target test -t cva/synthetic-test:local synthetic
#   generator: docker build -t cva/synthetic:local synthetic
FROM ghcr.io/astral-sh/uv:0.13.15@sha256:9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027 AS uv

FROM python:3.12.16-slim-trixie@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14 AS base
RUN apt-get update \
    && apt-get install --yes --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /repo/synthetic
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev --no-install-project
COPY src src
ENV PATH="/repo/synthetic/.venv/bin:$PATH" PYTHONPATH=/repo/synthetic/src PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 XDG_CACHE_HOME=/tmp/cache

FROM base AS test
RUN uv sync --locked --no-install-project
COPY tests tests
USER 10001
ENV COVERAGE_FILE=/tmp/.coverage
CMD ["python", "-m", "pytest", "-p", "no:cacheprovider", "--cov", "--cov-report=term-missing"]

FROM base
USER 10001
CMD ["python", "-m", "synthetic"]
