# TCF Trainer

A local, single-user trainer for the **TCF tout public** French exam: listening, dictation,
language structures, reading and vocabulary, with a daily plan that adapts to your level.

Runs entirely on your machine — no cloud services, no API keys.

## Development

```powershell
docker compose up -d db
cd backend
uv sync
uv run pytest
```
