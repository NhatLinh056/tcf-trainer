# Credits

## Voices (generated locally with Piper)

Audio is generated on your machine by [Piper](https://github.com/OHF-Voice/piper1-gpl)
(GPL-3.0), which TCF Trainer runs as a separate program. Voice models:

| Voice id | Model | Dataset | Licence |
|---|---|---|---|
| f1 | `fr_FR-siwis-medium` | [SIWIS French Speech Synthesis Database](https://datashare.is.ed.ac.uk/handle/10283/2353) | CC BY 4.0 |
| f2 | `fr_FR-upmc-medium`, speaker Jessica | [UPMC Jessica](https://github.com/marytts/upmc-jessica-data) | CC BY-SA 4.0 |
| m1, m2 | `fr_FR-upmc-medium`, speaker Pierre | [UPMC Pierre](https://github.com/marytts/upmc-pierre-data) | CC BY-SA 4.0 |

Model files come from [rhasspy/piper-voices](https://huggingface.co/rhasspy/piper-voices).

## Interface fonts

Be Vietnam Pro, Literata and Playwrite FR Moderne (the French school handwriting on the
Today page), all under the SIL Open Font License 1.1, installed from Fontsource.

## Learning content

Most exercises, texts, word lists and explanations in `content/` were written for this
project. They imitate the *format* of the TCF tout public as publicly described by
France Éducation international; no official test material is included.

Some reading texts are adapted from openly licensed sources. Each of those items names
its source page, licence and retrieval date:

- `content/reading/service-public-*.yaml`: adapted from Service-Public.gouv.fr / DILA,
  Licence Ouverte 2.0 (Etalab).
- `content/*/official-sources.yaml`: listening scripts, dictations and texts written from the
  facts on Service-Public.gouv.fr / DILA and info.gouv.fr (Service d'information du
  Gouvernement) pages, Licence Ouverte 2.0 (Etalab). Characters and situations are invented.
- `content/reading/wikinews.yaml`: adapted from French Wikinews articles by Wikinews
  contributors, CC BY-SA 4.0. Each item links the exact article revision. Because of the
  share-alike clause, that file as a whole (texts, questions, explanations) is shared
  under CC BY-SA 4.0.

## Open data used by the content tools

These datasets are downloaded to `data/sources/` on your machine (not committed). Content
built from them records its source, licence and author on each item.

| Source | Used for | Licence |
|---|---|---|
| [Tatoeba](https://tatoeba.org/fr/downloads) sentences | dictation and example sentences | CC BY 2.0 FR (some CC0) |
| Tatoeba recordings | dictation audio by real speakers | per recording: CC BY-SA 4.0 or CC BY 4.0 in `content/`; CC BY-NC 4.0 only in `content-local/`; recordings without a licence are never used |
| [Lexique 4](http://www.lexique.org/) — New, Pallier, Schalchli, Bourgin & Gimenes (2026), *Behavior Research Methods* 58(5) | word frequencies for the level tagger | CC BY-SA 4.0 |
| [FLELex](https://cental.uclouvain.be/cefrlex/flelex/) — François, Gala, Watrin & Fairon (2014), LREC | CEFR levels of words for the level tagger | CC BY-NC-SA 4.0 — used locally only, never redistributed |
| [Lingua Libre](https://lingualibre.org/) recordings on Wikimedia Commons | real-voice pronunciation of vocabulary words | per recording: CC BY-SA 4.0, CC BY 4.0 or CC0; the speaker is named on each item and on the word card; CC BY-SA 3.0 recordings are not used |
| [Wikinews en français](https://fr.wikinews.org/) | B2–C1 news reading texts | CC BY-SA 4.0 — "Wikinews contributors" with a link to the revision |
| [Service-Public.gouv.fr](https://www.service-public.gouv.fr/) "vos droits" (DILA) | reading texts about everyday administration | Licence Ouverte 2.0 (Etalab) — "Service-Public.gouv.fr / DILA" with the page URL and date |

## Listening to real voices

The app links to RFI *Français facile* and TV5Monde *Apprendre le français* for authentic
audio. Their content is not included in this repository.
