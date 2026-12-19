"""Downloading open sources and turning them into candidates for new content."""

import bz2
import io
import json
import tarfile
import zipfile
from datetime import date
from pathlib import Path

import pytest

from tcf.sources.candidates import (
    normalize_licence,
    service_public_excerpts,
    tatoeba_candidates,
)
from tcf.sources.fetch import SOURCES, fetch
from tcf.sources.lexicon import Lexicon

LEX = Path(__file__).parent / "fixtures" / "lexicon.tsv"
DAY = date(2026, 12, 19)


@pytest.fixture(scope="module")
def lex() -> Lexicon:
    return Lexicon.load(LEX)


def test_fetch_writes_manifest_with_sha256(tmp_path: Path) -> None:
    calls: list[str] = []

    def fake_get(url: str, dest: Path) -> None:
        calls.append(url)
        dest.write_bytes(b"data:" + url.encode())

    files = fetch("flelex", tmp_path, DAY, get=fake_get)
    assert calls == SOURCES["flelex"].urls
    assert all(f.parent == tmp_path / "flelex" / "2026-12-19" for f in files)
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    entry = manifest["flelex"]
    assert entry["licence"] == SOURCES["flelex"].licence
    assert entry["retrieved"] == "2026-12-19"
    assert len(entry["files"]) == len(files) and len(entry["files"][0]["sha256"]) == 64


def _bz2(path: Path, text: str) -> None:
    path.write_bytes(bz2.compress(text.encode("utf-8")))


def _tar(path: Path, member: str, text: str) -> None:
    data = text.encode("utf-8")
    with tarfile.open(path, "w:bz2") as tf:
        info = tarfile.TarInfo(member)
        info.size = len(data)
        tf.addfile(info, io.BytesIO(data))


@pytest.fixture()
def tatoeba_dir(tmp_path: Path) -> Path:
    d = tmp_path / "tatoeba"
    d.mkdir()
    sentences = {
        1: "Le chat mange dans la maison avec le petit.",      # ok, with audio, licence SA
        2: "Il va au train demain avec la petite maison.",     # audio without licence
        3: "Le chat mange dans la grande maison avec elle.",   # tagged 'quote'
        4: "Le chat mange.",                                   # too short
        5: "Le grand chat mange dans la maison pour le jour.",  # by-author tag
        6: "Le train part à midi pour la maison de elle.",     # ok, licence NC
    }
    _bz2(d / "fra_sentences_detailed.tsv.bz2", "".join(
        f"{i}\tfra\t{t}\tuser\t2020-01-01\t\\N\n" for i, t in sentences.items()))
    _tar(d / "sentences_with_audio.tar.bz2", "sentences_with_audio.csv",
         "1\t101\tvlecomte\tCC BY-SA 4.0\thttps://example.org\n"
         "2\t102\tsomeone\t\t\n"
         "3\t103\tvlecomte\tCC BY-SA 4.0\t\n"
         "4\t104\tvlecomte\tCC BY-SA 4.0\t\n"
         "5\t105\tvlecomte\tCC BY-SA 4.0\t\n"
         "6\t106\tPhoenix\tCC BY-NC 4.0\t\n")
    _tar(d / "tags.tar.bz2", "tags.csv", "3\tquote\n5\tby Victor Hugo\n1\tOK\n")
    _bz2(d / "fra-eng_links.tsv.bz2", "1\t900\n")
    _bz2(d / "eng_sentences.tsv.bz2", "900\teng\tThe cat eats in the house.\n")
    return d


def test_tatoeba_excludes_tagged_and_unlicensed_audio(tatoeba_dir: Path, lex: Lexicon) -> None:
    found = tatoeba_candidates(tatoeba_dir, lex, level="A1", theme=None, limit=10)
    assert [c.id for c in found] == [1, 6]
    first = found[0]
    assert (first.audio_id, first.audio_licence, first.audio_author) == (
        101, "CC-BY-SA-4.0", "vlecomte")
    assert first.en == "The cat eats in the house."
    assert found[1].audio_licence == "CC-BY-NC-4.0"


def test_tatoeba_level_and_theme_filter(tatoeba_dir: Path, lex: Lexicon) -> None:
    assert tatoeba_candidates(tatoeba_dir, lex, level="B1", theme=None, limit=10) == []
    only_transport = tatoeba_candidates(tatoeba_dir, lex, level="A1", theme="transports",
                                        limit=10)
    assert [c.id for c in only_transport] == [6]


def test_normalize_licence() -> None:
    assert normalize_licence("CC BY-NC 4.0") == "CC-BY-NC-4.0"
    assert normalize_licence("CC0 1.0") == "CC0-1.0"
    assert normalize_licence("") is None
    assert normalize_licence("Strange") == "unknown"


def _fiche(fid: str, subject: str, paragraphs: list[str]) -> str:
    body = "".join(f"<Paragraphe>{p}</Paragraphe>" for p in paragraphs)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<Publication xmlns:dc="http://purl.org/dc/elements/1.1/" ID="{fid}" '
        f'spUrl="https://www.service-public.gouv.fr/particuliers/vosdroits/{fid}">'
        f"<dc:title>Titre {fid}</dc:title><dc:subject>{subject}</dc:subject>"
        f"<Texte><Chapitre><Titre><Paragraphe>Chapitre un</Paragraphe></Titre>{body}"
        "</Chapitre><Chapitre><Titre><Paragraphe>Sources</Paragraphe></Titre>"
        "<Tableau><Cellule><Paragraphe>ignoré ignoré</Paragraphe></Cellule></Tableau>"
        "</Chapitre></Texte></Publication>")


def test_service_public_excerpt_lengths_and_subject(tmp_path: Path, lex: Lexicon) -> None:
    sentence = "Le chat mange dans la maison avec le petit et il va au train demain. "  # 14
    para = sentence * 6  # 84 words
    archive = tmp_path / "vosdroits.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("F1.xml", _fiche("F1", "Logement", [f"{para}{i}" for i in range(4)]))
        z.writestr("F2.xml", _fiche("F2", "Transports - Mobilité", [para]))  # too short
        z.writestr("R9.xml", "<Publication/>")
    found = service_public_excerpts(archive, lex, level="A1", theme=None, limit=10)
    assert [e.fiche_id for e in found] == ["F1", "F1"]
    assert all(150 <= e.words <= 300 for e in found)
    assert found[0].theme == "logement" and found[0].title == "Titre F1"
    assert found[0].url.endswith("/F1")
    assert "ignoré" not in found[0].text
    assert service_public_excerpts(archive, lex, level="A1", theme="transports", limit=5) == []


def test_service_public_skips_headings_and_repeats(tmp_path: Path, lex: Lexicon) -> None:
    sentence = "Le chat mange dans la maison avec le petit et il va au train demain. "
    para = sentence * 6
    fiche = _fiche("F3", "Logement", [para, para]).replace(
        "<Paragraphe>", "<TitreFlottant><Paragraphe>Sur internet</Paragraphe></TitreFlottant>"
        "<Cas><TitreRiche><Paragraphe>Votre cas</Paragraphe></TitreRiche></Cas><Paragraphe>", 1)
    archive = tmp_path / "vosdroits.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("F3.xml", fiche)
    found = service_public_excerpts(archive, lex, level="A1", theme=None, limit=10)
    assert found == []  # the second paragraph repeats the first: only 84 words remain
