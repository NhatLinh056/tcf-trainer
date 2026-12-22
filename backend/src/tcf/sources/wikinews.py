"""Fetch published French Wikinews articles via the official MediaWiki API (CC BY-SA 4.0)."""

import json
import time
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from tcf.audio.builder import user_agent
from tcf.config import get_settings
from tcf.sources.fetch import record_manifest
from tcf.sources.lexicon import Lexicon
from tcf.sources.tagger import _words, text_level
from tcf.sources.themes import theme_of

WIKINEWS_API = "https://fr.wikinews.org/w/api.php"
WIKINEWS_LICENCE = "CC-BY-SA-4.0"
WIKINEWS_AUTHOR = "Contributeurs de Wikinews"
EXCERPT_MIN, EXCERPT_MAX = 140, 300
_EXTRACT_BATCH = 20  # Wikimedia MediaWiki API cap for prop=extracts

_STOP_HEADINGS = frozenset({
    "sources",
    "voir aussi",
    "références",
    "liens externes",
    "sur les autres projets",
    "notes et références",
})

WIKINEWS_CATEGORY_THEMES: dict[str, str] = {
    "transport": "transports",
    "logement": "logement",
    "immobilier": "logement",
    "travail": "travail",
    "emploi": "travail",
    "économie": "travail",
    "santé": "santé",
    "médecine": "santé",
    "éducation": "études",
    "enseignement": "études",
    "culture": "loisirs",
    "sport": "loisirs",
    "cinéma": "loisirs",
    "musique": "loisirs",
    "alimentation": "alimentation",
    "gastronomie": "alimentation",
    "environnement": "environnement",
    "climat": "environnement",
    "écologie": "environnement",
    "média": "médias",
    "presse": "médias",
    "politique": "société",
    "société": "société",
    "justice": "société",
    "droit": "société",
    "science": "technologie",
    "technologie": "technologie",
    "informatique": "technologie",
    "espace": "technologie",
    "tourisme": "voyage",
    "voyage": "voyage",
}


def _get_json(url: str) -> dict[str, Any]:
    contact = get_settings().download_contact
    req = urllib.request.Request(url, headers={"User-Agent": user_agent(contact)})
    with urllib.request.urlopen(req, timeout=30) as response:  # noqa: S310 (fixed https API)
        payload: dict[str, Any] = json.loads(response.read().decode("utf-8"))
    return payload


def _api_url(params: dict[str, str]) -> str:
    return f"{WIKINEWS_API}?{urllib.parse.urlencode(params)}"


def fetch_wikinews(
    root: Path,
    day: date,
    *,
    limit: int = 60,
    category: str = "Catégorie:Article publié",
    fetch_json: Callable[[str], dict[str, Any]] | None = None,
    delay: float = 0.5,
) -> Path:
    """Fetch recent published articles via MediaWiki API and save ``articles.json``."""
    getter = fetch_json or _get_json
    pageids: list[int] = []
    seen: set[int] = set()
    cmcontinue: str | None = None

    while len(pageids) < limit:
        params = {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": category,
            "cmnamespace": "0",
            "cmsort": "timestamp",
            "cmdir": "desc",
            "cmlimit": str(min(50, limit - len(pageids))),
            "format": "json",
            "formatversion": "2",
        }
        if cmcontinue:
            params["cmcontinue"] = cmcontinue
        data = getter(_api_url(params))
        for member in data.get("query", {}).get("categorymembers", []):
            pid = int(member["pageid"])
            if pid not in seen:
                seen.add(pid)
                pageids.append(pid)
                if len(pageids) >= limit:
                    break
        cmcontinue = data.get("continue", {}).get("cmcontinue")
        if not cmcontinue or len(pageids) >= limit:
            break
        if delay:
            time.sleep(delay)

    articles: list[dict[str, Any]] = []
    for start in range(0, len(pageids), _EXTRACT_BATCH):
        if start and delay:
            time.sleep(delay)
        batch = pageids[start : start + _EXTRACT_BATCH]
        data = getter(_api_url({
            "action": "query",
            "prop": "extracts|revisions|categories",
            "explaintext": "1",
            "exsectionformat": "plain",
            "rvprop": "ids|timestamp",
            "cllimit": "50",
            "pageids": "|".join(str(pid) for pid in batch),
            "format": "json",
            "formatversion": "2",
        }))
        for page in data.get("query", {}).get("pages", []):
            revs = page.get("revisions") or []
            text = (page.get("extract") or "").strip()
            if not revs or not text:
                continue
            rev = revs[0]
            revid = rev.get("revid")
            if not revid:
                continue
            articles.append({
                "pageid": int(page["pageid"]),
                "revid": int(revid),
                "title": str(page.get("title", "")).strip(),
                "url": f"https://fr.wikinews.org/w/index.php?oldid={revid}",
                "timestamp": str(rev.get("timestamp", "")),
                "categories": [str(c["title"]) for c in page.get("categories", [])],
                "text": text,
            })

    folder = root / "wikinews" / day.isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    out_path = folder / "articles.json"
    out_path.write_text(
        json.dumps(articles, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    record_manifest(
        root,
        "wikinews",
        licence="CC BY-SA 4.0",
        credit=WIKINEWS_AUTHOR,
        url="https://fr.wikinews.org/",
        day=day,
        files=[out_path],
    )
    return out_path


@dataclass
class WikinewsExcerpt:
    pageid: int
    revid: int
    url: str
    title: str
    theme: str | None
    text: str
    words: int
    level: str
    licence: str
    author: str
    retrieved: str


def _clean_paragraphs(text: str) -> list[str]:
    out: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        heading = line.strip("=").strip().lower()
        if heading in _STOP_HEADINGS:
            break
        if line.startswith("=") and line.endswith("="):
            continue
        if len(line.split()) < 6:
            continue
        out.append(" ".join(line.split()))
    return out


def _category_theme(categories: list[str]) -> str | None:
    for cat in categories:
        lowered = cat.lower()
        for fragment, theme in WIKINEWS_CATEGORY_THEMES.items():
            if fragment in lowered:
                return theme
    return None


def wikinews_excerpts(
    dump_path: Path, lex: Lexicon, level: str, theme: str | None, limit: int
) -> list[WikinewsExcerpt]:
    """Extract 140–300-word reading excerpts from a saved ``articles.json`` dump."""
    articles: list[dict[str, Any]] = json.loads(dump_path.read_text(encoding="utf-8"))
    retrieved = dump_path.parent.name if re_date(dump_path.parent.name) else ""
    found: list[WikinewsExcerpt] = []

    for article in articles:
        paragraphs = _clean_paragraphs(str(article.get("text", "")))
        buffer: list[str] = []
        seen: set[str] = set()
        chunks: list[str] = []
        for para in paragraphs:
            if para in seen:
                continue
            seen.add(para)
            n = len(para.split())
            if n > EXCERPT_MAX:
                buffer = []
                continue
            if buffer and sum(len(p.split()) for p in buffer) + n > EXCERPT_MAX:
                buffer = []
            buffer.append(para)
            if sum(len(p.split()) for p in buffer) >= EXCERPT_MIN:
                chunks.append("\n".join(buffer))
                buffer = []

        cat_theme = _category_theme(list(article.get("categories") or []))
        for text in chunks:
            inferred_theme = theme_of(_words(text)) or cat_theme
            if theme is not None and inferred_theme != theme:
                continue
            estimated = text_level(text, lex).level
            if estimated != level:
                continue
            found.append(WikinewsExcerpt(
                pageid=int(article["pageid"]),
                revid=int(article["revid"]),
                url=str(article["url"]),
                title=str(article["title"]),
                theme=inferred_theme,
                text=text,
                words=len(text.split()),
                level=estimated,
                licence=WIKINEWS_LICENCE,
                author=WIKINEWS_AUTHOR,
                retrieved=retrieved,
            ))
            if len(found) >= limit:
                return found
    return found


def re_date(value: str) -> bool:
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True
