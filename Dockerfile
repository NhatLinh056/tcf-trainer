FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npx vite build

FROM python:3.12-slim AS app
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock backend/README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/alembic.ini ./
COPY backend/alembic ./alembic
COPY backend/src ./src
RUN uv sync --frozen --no-dev

COPY content /app/content
COPY --from=web /web/dist /app/static

RUN mkdir -p /data/audio && chmod -R 777 /data

ENV TCF_CONTENT_DIR=/app/content \
    TCF_DATA_DIR=/data \
    TCF_AUDIO_DIR=/data/audio \
    TCF_STATIC_DIR=/app/static \
    TCF_MULTI_USER=true \
    PORT=7860

EXPOSE 7860
CMD ["python", "-m", "tcf.deploy_boot"]
