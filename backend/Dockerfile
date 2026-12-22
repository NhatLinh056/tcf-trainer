FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --group tts --no-install-project
COPY alembic.ini ./
COPY alembic ./alembic
COPY src ./src
RUN uv sync --frozen --no-dev --group tts

ENV TCF_CONTENT_DIR=/content \
    TCF_DATA_DIR=/data \
    TCF_AUDIO_DIR=/data/audio \
    TCF_VOICES_DIR=/data/voices
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn tcf.main:app --host 0.0.0.0 --port 8000"]
