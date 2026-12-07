FROM node:22-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm AS dependencies
COPY --from=ghcr.io/astral-sh/uv:0.11.3 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_LINK_MODE=copy
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache

FROM python:3.12-slim-bookworm AS runtime
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=8000 SAFESHIP_DB=/app/data/safeship.sqlite3
COPY --from=dependencies /app/.venv .venv
COPY backend/ backend/
COPY knowledge_base/ knowledge_base/
COPY evaluation/fixtures.json evaluation/fixtures.json
COPY --from=ui /ui/dist frontend/dist
RUN useradd --system --uid 10001 --user-group --no-create-home safeship \
    && install -d -o safeship -g safeship /app/data
USER safeship
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=4s --start-period=20s \
    CMD ["/app/.venv/bin/python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/api/health', timeout=3).close()"]
CMD ["/bin/sh", "-c", "exec /app/.venv/bin/python -m uvicorn backend.main:app --host 0.0.0.0 --port \"$PORT\" --no-proxy-headers"]
