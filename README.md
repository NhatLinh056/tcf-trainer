# TCF Trainer

A local, single-user trainer for the **TCF tout public** French exam. It covers the three
compulsory parts — listening (*compréhension orale*), language structures (*maîtrise des
structures de la langue*) and reading (*compréhension écrite*) — plus dictation and
spaced-repetition vocabulary, with a daily plan that adapts to your level.

Everything runs on your machine: no cloud services, no API keys, no tracking.

## Features

- **Starting level and target level** — choose A2, B1, B2 or C1 and an exam date, then pick your
  current level or take a short placement test, drawn at random each time.
- **Learning path** — 44 units from A1 to C1, each one or two grammar points practised on a
  theme. You start at the level of your weakest part; a 10-question checkpoint (80 % to
  pass) finishes a unit or lets you skip it. The pace is checked against your exam date,
  keeping the last four weeks for mock exams.
- **Daily plan** — about an hour a day (configurable), weighted towards listening. About
  70 % comes from the current unit; the rest targets weak topics, items you should get
  right about 70 % of the time, and topics left aside for a while. Due reviews come first,
  grammar exercises follow the lesson, items go from easy to hard, and the unit's checkpoint
  is added once its grammar has been practised enough.
- **Mistake notebook** — every wrong answer, mock exams included, comes back after 2 days and
  again a week later; it leaves the notebook once it is right both times.
- **Knowledge** — grammar lessons in path order with examples to listen to, common
  mistakes and quick checks, TCF tips, and vocabulary progress by theme.
- **Listening** — TCF-style questions with audio in several voices, in *exam* mode (one
  listen) or *practice* mode (replay, 0.8× speed, transcript after answering).
- **Dictation** — type what you hear on a French school-notebook page, with an accent
  keyboard. **Ctrl** (pressed alone) replays the sentence, **Enter** checks it: right words
  are marked green, wrong ones crossed out without showing the answer, so you listen again
  and fix them until the sentence is right (or reveal it). The first check is the score;
  misspelt words go to your vocabulary reviews.
- **Structures and reading** — multiple-choice questions with explanations in Vietnamese;
  click any word in a text to look it up or add it to your word book.
- **Vocabulary** — FSRS spaced repetition, flashcards, listen-and-type, and a personal
  word book.
- **Adaptive selection** — an Elo-style rating on the TCF scale (100–699) for you (per part
  and per topic) and for every question picks exercises just above your level.
- **Mock exams** — each form stays out of practice until submitted. Timed sections (listening
  25 min, structures 15 min, reading 45 min), one listen, no going back. Each part gets a
  score estimate on the TCF scale (Rasch model) with its margin of error and CEFR level, and
  the result shows the topics to practise. A full random exam and a 30-minute short one are
  drawn from the practice questions. The app suggests one a month, then one a week in the
  last four weeks.
- **Question reports** — report a wrong question from practice (it is hidden until fixed);
  `tcf items report` lists questions whose distractors are chosen more than the key.
- **Progress** — four weeks of practice accuracy, the five topics with most errors and
  completed mock scores compared with the current target level.
- **Backup** — export and restore progress, learned question difficulties and reports
  as one JSON file. Completed results are retained. Live sessions are not resumed.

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
`planner`, `path`, `exam`, `backup`, `audio`, `sources`), each with its models, service logic
and router. Activity is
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

Recordings by real speakers come from Wikimedia Commons, which throttles anonymous downloads
hard. To download them faster, put a contact address in a `.env` file next to
`docker-compose.yml` (it is git-ignored): `TCF_DOWNLOAD_CONTACT=you@example.org`. It is sent
only in the User-Agent of those downloads, as Wikimedia's robot policy asks.

## Content

The shipped content is original or openly licensed (see [CREDITS](CREDITS.md)):

| Kind | Amount |
|---|---|
| Grammar lessons | 46, each with 3 spoken examples, common mistakes and 3 quick checks, plus 10 TCF tips |
| Structures questions | 432, at least 8 per grammar lesson |
| Listening questions | 515 (A1 32, A2 139, B1 155, B2 116, C1 73), including 20 extended B1 dialogues using Piper |
| Reading texts | 210 (A1 12, A2 46, B1 67, B2 60, C1 25): 50 adapted from Service-Public.gouv.fr, 21 from Wikinews |
| Dictations | 117 (A1 8, A2 23, B1 44, B2 26, C1 16), of which 6 recorded by a real speaker (Tatoeba) |
| Vocabulary | about 1,260 words by theme; 563 also recorded by real speakers (Lingua Libre) |
| Mock exams | Forms A, B, C and D, each with 29 listening, 18 structures and 29 reading questions (A1–C1) |

`content-local/` (not committed) can hold packs whose licence forbids redistribution, such as
Tatoeba dictations recorded under CC BY-NC; `scripts/place_answers.py` moves the right answer
of newly written questions (written first) to a slot fixed by the item id.

## Upgrade an existing installation

Finish any open exam or checkpoint and save a backup from Settings. Run these commands
from the repository root. Compose keeps the existing database volume and applies the
migration on API startup. All three published ports are bound to 127.0.0.1.

```powershell
docker compose up -d --build
docker compose exec -T api alembic current   # wait for 0004 (head)
.\scripts\import.ps1
```

Refresh the browser after upgrading. Older attempts keep their history but cannot be
assigned to a particular sitting. Restart unfinished tests. Older version 1 backups
without question state or reports leave those fields unchanged on restore.

## Add content

Content lives in `content/` as YAML packs — see [`content/README.md`](content/README.md) for
the format. After adding or editing a pack:

```powershell
.\scripts\import.ps1
```

Import is idempotent: edited items are updated, removed items are hidden (never deleted),
and your progress is kept.

## Open data tools

The `sources` package turns openly licensed data into candidates for new exercises (the
exercises themselves are still written by hand). Raw downloads go to `data/sources/` with
a checksummed `manifest.json` and are never committed.

```powershell
cd backend
uv run tcf sources fetch tatoeba          # also: lexique, flelex, service-public
uv run tcf lexicon build                  # word → CEFR level table in data/lexicon.tsv
uv run tcf tag text "Il faut que tu viennes demain."
uv run tcf tag calibrate ../content       # agreement with the levels of existing items
uv run tcf candidates tatoeba --level A2 --theme transports --limit 20
uv run tcf candidates service-public --level B1 --theme logement --limit 5
```

The level tagger combines vocabulary coverage (Lexique 4 frequencies and FLELex textbook
levels) with advanced grammar patterns; on the shipped items it agrees within one level
90 % of the time. Dictations can use recordings by real people from Tatoeba: they are
downloaded once, one file per second.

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
npm run build
npx playwright install chromium
npm run test:e2e         # uses Docker, uv and a disposable PostgreSQL database
npm run gen:api          # regenerate TypeScript types after changing the API
```

## Licence

Code: MIT (see [LICENSE](LICENSE)). Voices and data sources: see [CREDITS.md](CREDITS.md).
