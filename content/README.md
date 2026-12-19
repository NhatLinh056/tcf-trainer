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
| `grammar_notes` | `id, level, title, body_md` (Vietnamese) |
| `structures` | `id, level, topic, prompt, options[4], answer (0-3), explanation_vi, grammar_note?` |
| `listening` | `id, level, topic, format (dialogue/announcement/voicemail/interview/news), script [{voice: f1/f2/m1/m2, text}], prompt, options[4], answer, explanation_vi` |
| `reading` | `id, level, topic, format (notice/email/ad/article/letter), title, text, questions [{id, prompt, options[4], answer, explanation_vi}]` |
| `dictation` | `id, level, topic, title, voice, sentences [..]` |

`level` is one of `A1 A2 B1 B2 C1 C2`. Examples: `backend/tests/fixtures/content/`.
