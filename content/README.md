# Content packs

Learning content lives here as YAML files: `content/<kind>/<name>.yaml`.
Every file has a `kind` and a list of `items`. Ids must be unique across all packs,
lowercase, and made of letters, digits and dashes.

Validate with `uv run tcf validate ../content` (from `backend/`) and import with
`./scripts/import.ps1`. Re-importing is safe: edited items are updated, removed items
are hidden (never deleted), and progress is kept.

All content must be original or openly licensed (see `CREDITS.md`). Never copy official
TCF items or material from prep books.

## Kinds

| kind | fields |
|---|---|
| `vocab` | `id, fr, vi, pos (noun/verb/adj/adv/expr/other), gender (m/f/null), level, theme, example_fr?, example_vi?` |
| `grammar_notes` | `id, level, title, body_md` (Vietnamese), `category (grammar/strategy)?, order?, examples [{fr, vi}]?, pitfalls_vi?, quick_check [{id, prompt, options, answer, explanation_vi}]?` |
| `structures` | `id, level, topic, prompt, options[4], answer (0-3), explanation_vi, grammar_note?` |
| `listening` | `id, level, topic, format (dialogue/announcement/voicemail/interview/news), script [{voice: f1/f2/m1/m2, text}], prompt, options[4], answer, explanation_vi` |
| `reading` | `id, level, topic, format (notice/email/ad/article/letter), title, text, questions [{id, prompt, options[4], answer, explanation_vi}]` |
| `dictation` | `id, level, topic, title, voice, sentences [..], audio [{url, licence, author}]?` (one recording per sentence) |
| `path` | `id, level, order, title_vi, grammar_note_ids [..], theme, format_focus?` (one unit of the learning path) |

`level` is one of `A1 A2 B1 B2 C1 C2`. Examples: `backend/tests/fixtures/content/`.

## Provenance and held-out exams

Structures, listening, reading and dictation items may also carry:

- `source: {name, url, licence, author?, retrieved}` — where a text or recording comes from.
  Licences: `original, CC0-1.0, CC-BY-2.0-FR, CC-BY-2.5, CC-BY-4.0, CC-BY-SA-4.0,
  etalab-2.0` are allowed here. Non-commercial (`CC-BY-NC-*`) or `unknown` licences may
  only be used in `content-local/`, which is not committed.
- `split: practice | exam` and `exam_form: A` — exam items are kept out of all practice
  until their form has been taken once as a mock exam.
- `evidence` (listening and reading questions) — the words of the text that prove the
  answer. Required for sourced and exam items; `tcf check` verifies it is in the text.
- `level_source: auto | reviewed` — whether the level was set by `tcf tag` or by a person.

Run `uv run tcf check ../content` for the content checks (evidence, reused texts, answer
always the longest option).
