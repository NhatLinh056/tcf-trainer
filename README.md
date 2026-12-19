# TCF Trainer

A local, single-user trainer for the **TCF tout public** French exam. It covers the three
compulsory parts — listening (*compréhension orale*), language structures (*maîtrise des
structures de la langue*) and reading (*compréhension écrite*) — plus dictation and
spaced-repetition vocabulary, with a daily plan that adapts to your level.

Everything runs on your machine: no cloud services, no API keys, no tracking.

## Features

- **Placement test and target level** — choose A2, B1, B2 or C1 and an exam date; a short
  placement test sets your starting level for each part.
- **Daily plan** — about an hour a day (configurable), weighted towards listening. The plan
  is fixed for the day and tracks what you have done.
- **Listening** — TCF-style questions with audio in several voices, in *exam* mode (one
  listen) or *practice* mode (replay, 0.8× speed, transcript after answering).
- **Dictation** — type what you hear on a French school-notebook page, with an accent
  keyboard and word-by-word correction. Misspelt words go to your vocabulary reviews.
- **Structures and reading** — multiple-choice questions with explanations in Vietnamese;
  click any word in a text to look it up or add it to your word book.
- **Vocabulary** — FSRS spaced repetition, flashcards, listen-and-type, and a personal
  word book.
- **Adaptive selection** — an Elo-style rating on the TCF scale (100–699) for you (per part
  and per topic) and for every question picks exercises just above your level.
- **Backup** — export and restore all progress as one JSON file.

## Architecture

```mermaid
flowchart LR
  subgraph Browser
    UI[React + TypeScript SPA]
  end
  subgraph Docker Compose
    NGINX[nginx :8080] -->|/api, /audio| API[FastAPI :8000]
    API --> DB[(PostgreSQL 16)]
    API --> AUDIO[/data/audio WAV cache/]
  end
  UI --> NGINX
  CONTENT[content/*.yaml] -->|tcf import| API
  PIPER[Piper TTS process] -->|tcf audio build| AUDIO
```

| Part | Stack |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, Typer CLI |
| Database | PostgreSQL 16 |
| Scheduling | Elo-style ratings (`tcf/rating.py`), FSRS via the `fsrs` library (`tcf/vocab/srs.py`) |
| Audio | Piper neural TTS, run as a separate process; files cached by a hash of voice and text |
| Frontend | React, TypeScript, Vite, TanStack Query, types generated from the OpenAPI schema |
| Tests | pytest against a real PostgreSQL, Vitest + Testing Library; GitHub Actions CI |

The backend is organised by feature (`content`, `practice`, `dictation`, `vocab`, `profile`,
`planner`, `backup`, `audio`), each with its models, service logic and router. Activity is
always recorded with the learner's **local date** sent by the browser, so studying at 6 am in
Vietnam never counts for the previous day on a server running in UTC.

## Run it (Windows)

Requirements: [Docker Desktop](https://www.docker.com/products/docker-desktop/) running.

```powershell
.\scripts\setup.ps1
```

This builds and starts the app, downloads the voice models, imports the content, generates
the audio and puts a **TCF Trainer** shortcut on the desktop (it opens the app in its own
Edge window). Afterwards the app starts with Docker Desktop; open the shortcut or
<http://localhost:8080>.

## Add content

Content lives in `content/` as YAML packs — see [`content/README.md`](content/README.md) for
the format. After adding or editing a pack:

```powershell
.\scripts\import.ps1
```

Import is idempotent: edited items are updated, removed items are hidden (never deleted),
and your progress is kept.

## Development

```powershell
docker compose up -d db

cd backend
uv sync
uv run pytest            # backend tests (uses the tcf_test database)
uv run ruff check . ; uv run mypy src
uv run uvicorn tcf.main:app --reload

cd ..\frontend
npm install
npm run dev              # http://localhost:5173, proxies /api to :8000
npm test
npm run gen:api          # regenerate TypeScript types after changing the API
```

## Licence

Code: MIT (see [LICENSE](LICENSE)). Voices and data sources: see [CREDITS.md](CREDITS.md).
