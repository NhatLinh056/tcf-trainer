"""Download the open data sources into ``data/sources/<name>/<date>/``.

Only official dump files are fetched (no HTML crawling). Every download is
recorded in ``data/sources/manifest.json`` with its size, SHA-256, licence and
date, so each content item can be traced back to the file it came from.
"""

import hashlib
import json
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

USER_AGENT = "tcf-trainer (personal study tool)"


@dataclass(frozen=True)
class Source:
    urls: list[str]
    licence: str
    credit: str
    homepage: str


_TATOEBA = "https://downloads.tatoeba.org/exports"
SOURCES: dict[str, Source] = {
    "tatoeba": Source(
        urls=[f"{_TATOEBA}/per_language/fra/fra_sentences_detailed.tsv.bz2",
              f"{_TATOEBA}/sentences_with_audio.tar.bz2",
              f"{_TATOEBA}/per_language/vie/vie_sentences.tsv.bz2",
              f"{_TATOEBA}/per_language/fra/fra-vie_links.tsv.bz2",
              f"{_TATOEBA}/per_language/fra/fra-eng_links.tsv.bz2",
              f"{_TATOEBA}/per_language/eng/eng_sentences.tsv.bz2",
              f"{_TATOEBA}/tags.tar.bz2"],
        licence="Sentences CC BY 2.0 FR (some CC0); audio licence per recording "
                "(empty = not reusable)",
        credit="Tatoeba contributors", homepage="https://tatoeba.org/fr/downloads"),
    "lexique": Source(
        urls=["https://www.lexique.org/databases/Lexique/Lexique415.zip"],
        licence="CC BY-SA 4.0",
        credit="New, Pallier, Schalchli, Bourgin & Gimenes (2026), Lexique 4, "
               "Behavior Research Methods 58(5)",
        homepage="https://www.lexique.org/"),
    "flelex": Source(
        urls=["https://cental.uclouvain.be/cefrlex/static/resources/fr/FleLex_CRF.csv"],
        licence="CC BY-NC-SA 4.0 (local use only, never commit)",
        credit="François, Gala, Watrin & Fairon (2014), FLELex, LREC",
        homepage="https://cental.uclouvain.be/cefrlex/flelex/download/"),
    "service-public": Source(
        urls=["https://lecomarquage.service-public.gouv.fr/vdd/3.5/part/zip/"
              "vosdroits-latest.zip"],
        licence="Licence Ouverte 2.0 (etalab-2.0)",
        credit="Service-Public.gouv.fr / DILA",
        homepage="https://www.data.gouv.fr/datasets/53699fe5a3a729239d206232"),
}


def http_get(url: str, dest: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=120) as response:  # noqa: S310 (fixed https URLs)
        tmp = dest.with_suffix(dest.suffix + ".part")
        with tmp.open("wb") as fh:
            while chunk := response.read(1 << 20):
                fh.write(chunk)
    tmp.replace(dest)


def record_manifest(
    root: Path,
    name: str,
    *,
    licence: str,
    credit: str,
    url: str,
    day: date,
    files: list[Path],
) -> None:
    """Update ``root/manifest.json`` for source ``name`` with file sizes and SHA-256."""
    manifest_path = root / "manifest.json"
    manifest = (json.loads(manifest_path.read_text(encoding="utf-8"))
                if manifest_path.is_file() else {})
    manifest[name] = {
        "licence": licence, "credit": credit, "url": url,
        "retrieved": day.isoformat(),
        "files": [{"path": f.relative_to(root).as_posix(), "bytes": f.stat().st_size,
                   "sha256": hashlib.sha256(f.read_bytes()).hexdigest()} for f in files],
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                             encoding="utf-8", newline="\n")


def fetch(name: str, root: Path, day: date,
          get: Callable[[str, Path], None] = http_get) -> list[Path]:
    """Download every file of source ``name``; update ``root/manifest.json``."""
    source = SOURCES[name]
    folder = root / name / day.isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    files = []
    for url in source.urls:
        dest = folder / url.rsplit("/", 1)[-1]
        get(url, dest)
        files.append(dest)

    record_manifest(
        root,
        name,
        licence=source.licence,
        credit=source.credit,
        url=source.homepage,
        day=day,
        files=files,
    )
    return files
