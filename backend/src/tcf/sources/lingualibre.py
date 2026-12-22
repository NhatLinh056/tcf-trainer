"""Match Lingua Libre French recordings on Wikimedia Commons via the official API."""

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import yaml

from tcf.audio.builder import user_agent
from tcf.config import get_settings
from tcf.content.schemas import AudioRef, Licence, VocabItem
from tcf.text import normalize_word, strip_article

COMMONS_API = "https://commons.wikimedia.org/w/api.php"
# Matches CREDITS.md: CC BY-SA 3.0, NC, and unknown licences are excluded.
ALLOWED_LICENCES = frozenset({"CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0"})
_LICENCE_RANK = {"CC0-1.0": 0, "CC-BY-4.0": 1, "CC-BY-SA-4.0": 2}
_PREFERRED_AUTHORS = ("Sartus85", "Poslovitch", "WikiLucas00", "LoquaxFR")
_LL_TITLE = re.compile(r"^File:LL-Q150 \(fra\)-(.+?)-([^/]+)\.wav$", re.IGNORECASE)
_FLOW_ITEM = re.compile(r"^(\s*-\s*\{id:\s*([a-z0-9][a-z0-9-]*)\b.*)\}\s*$")


def _get_json(url: str) -> dict[str, Any]:
    contact = get_settings().download_contact
    req = urllib.request.Request(url, headers={"User-Agent": user_agent(contact)})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as response:  # noqa: S310
                payload: dict[str, Any] = json.loads(response.read().decode("utf-8"))
            return payload
        except urllib.error.HTTPError as err:
            if err.code == 429 and attempt < 3:
                header = err.headers.get("Retry-After", "")
                wait = float(header) if header.isdigit() else 5.0 * (attempt + 1)
                time.sleep(min(wait, 30.0))
                continue
            raise
    raise RuntimeError("unreachable")


def normalize_commons_licence(raw: str) -> str | None:
    """Return a permitted licence tag (CC0-1.0 / CC-BY-4.0 / CC-BY-SA-4.0) or None."""
    cleaned = " ".join(raw.strip().lower().split())
    if cleaned in ("cc0", "cc0 1.0", "cc0-1.0"):
        return "CC0-1.0"
    if cleaned in ("cc by 4.0", "cc-by-4.0"):
        return "CC-BY-4.0"
    if cleaned in ("cc by-sa 4.0", "cc-by-sa-4.0"):
        return "CC-BY-SA-4.0"
    return None


def parse_ll_filename(title: str) -> tuple[str, str] | None:
    """Extract ``(author, word)`` from a Lingua Libre Commons filename."""
    match = _LL_TITLE.match(title.strip())
    if not match:
        return None
    author = match.group(1).strip()
    word = match.group(2).replace("_", " ").strip()
    return (author, word) if author and word else None


def search_term_for_vocab(fr: str) -> str:
    return strip_article(normalize_word(fr))


def transcoded_mp3_url(wav_url: str) -> str | None:
    """Derive Wikimedia's transcoded MP3 URL from a Commons WAV URL."""
    marker = "/wikipedia/commons/"
    if marker not in wav_url or not wav_url.lower().endswith(".wav"):
        return None
    prefix, rel = wav_url.split(marker, 1)
    if rel.startswith("transcoded/"):
        return None
    filename = rel.rsplit("/", 1)[-1]
    return f"{prefix}{marker}transcoded/{rel}/{filename}.mp3"


def pick_mp3_url(info: dict[str, Any]) -> str | None:
    for derivative in info.get("derivatives") or []:
        src = str(derivative.get("src") or "")
        mime = str(derivative.get("type") or "")
        if src and (mime == "audio/mpeg" or src.lower().endswith(".mp3")):
            return f"https:{src}" if src.startswith("//") else src
    return transcoded_mp3_url(str(info.get("url") or ""))


def find_lingualibre_audio(
    fr: str,
    *,
    fetch_json: Callable[[str], dict[str, Any]] | None = None,
) -> AudioRef | None:
    """Find the best permitted Lingua Libre French recording for ``fr``."""
    target = search_term_for_vocab(fr)
    if not target:
        return None
    getter = fetch_json or _get_json
    params = {
        "action": "query",
        "generator": "search",
        "gsrnamespace": "6",
        "gsrlimit": "15",
        "gsrsearch": f'intitle:"LL-Q150 (fra)" intitle:"{target}.wav"',
        "prop": "videoinfo",
        "viprop": "url|derivatives|extmetadata",
        "format": "json",
        "formatversion": "2",
    }
    data = getter(f"{COMMONS_API}?{urllib.parse.urlencode(params)}")
    candidates: list[tuple[tuple[int, int, str], AudioRef]] = []

    for page in data.get("query", {}).get("pages", []):
        parsed = parse_ll_filename(str(page.get("title") or ""))
        if parsed is None:
            continue
        author, word = parsed
        if normalize_word(word) != target:
            continue
        videoinfo = page.get("videoinfo") or []
        if not videoinfo:
            continue
        info = videoinfo[0]
        ext = info.get("extmetadata") or {}
        licence_raw = str((ext.get("LicenseShortName") or {}).get("value") or "")
        licence = normalize_commons_licence(licence_raw)
        if licence is None or licence not in ALLOWED_LICENCES:
            continue
        mp3_url = pick_mp3_url(info)
        if not mp3_url:
            continue
        author_rank = (
            _PREFERRED_AUTHORS.index(author)
            if author in _PREFERRED_AUTHORS
            else len(_PREFERRED_AUTHORS)
        )
        ref = AudioRef(url=mp3_url, licence=cast(Licence, licence), author=author)
        candidates.append(((_LICENCE_RANK[licence], author_rank, author.lower()), ref))

    if not candidates:
        return None
    candidates.sort(key=lambda pair: pair[0])
    return candidates[0][1]


def patch_vocab_yaml_audio(yaml_path: Path, matches: dict[str, AudioRef]) -> int:
    """Insert ``audio:`` on matching flow-style items in a vocab YAML pack."""
    if not matches:
        return 0
    original = yaml_path.read_text(encoding="utf-8")
    out_lines: list[str] = []
    patched = 0

    for line in original.splitlines():
        match = _FLOW_ITEM.match(line)
        if match and "audio:" not in line:
            prefix, item_id = match.group(1), match.group(2)
            ref = matches.get(item_id)
            if ref is not None:
                url_q = json.dumps(ref.url, ensure_ascii=False)
                author_q = json.dumps(ref.author, ensure_ascii=False)
                out_lines.append(
                    f"{prefix}, audio: {{url: {url_q}, licence: {ref.licence}, "
                    f"author: {author_q}}}}}"
                )
                patched += 1
                continue
        out_lines.append(line)

    if patched == 0:
        return 0
    updated = "\n".join(out_lines) + ("\n" if original.endswith("\n") else "")
    parsed = yaml.safe_load(updated)
    for item in parsed.get("items", []):
        VocabItem.model_validate(item)
    tmp = yaml_path.with_suffix(yaml_path.suffix + ".tmp")
    tmp.write_text(updated, encoding="utf-8", newline="\n")
    tmp.replace(yaml_path)
    return patched
