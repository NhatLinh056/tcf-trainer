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


def test_tatoeba_fra_vie_and_public_only(tatoeba_dir: Path, lex: Lexicon) -> None:
    _bz2(tatoeba_dir / "fra-vie_links.tsv.bz2", "1\t500\n")
    _bz2(tatoeba_dir / "vie_sentences.tsv.bz2", "500\tvie\tCon mèo ăn trong nhà.\n")

    public = tatoeba_candidates(tatoeba_dir, lex, level="A1", theme=None, limit=10,
                                public_only=True)
    assert [c.id for c in public] == [1]
    assert public[0].vi == "Con mèo ăn trong nhà."

    with_vi = tatoeba_candidates(tatoeba_dir, lex, level="A1", theme=None, limit=10,
                                 has_vi=True)
    assert [c.id for c in with_vi] == [1]
    assert with_vi[0].vi == "Con mèo ăn trong nhà."


def test_wikinews_fetch_and_excerpts(tmp_path: Path, lex: Lexicon) -> None:
    from tcf.sources.wikinews import fetch_wikinews, wikinews_excerpts

    para = "Le chat mange dans la maison avec le petit et il va au train demain. " * 6
    long_text = f"{para}\n\n{para} Et demain.\n\n== Sources ==\nIgnored source line."
    calls: list[str] = []

    def fake_json(url: str) -> dict[str, object]:
        calls.append(url)
        if "list=categorymembers" in url:
            if "cmcontinue=" not in url:
                return {
                    "query": {"categorymembers": [{"pageid": i} for i in range(1, 22)]},
                    "continue": {"cmcontinue": "next"},
                }
            return {"query": {"categorymembers": [{"pageid": 22}]}}
        if "pageids=1%7C" not in url and "pageids=1|" not in url:
            return {"query": {"pages": []}}
        if "pageids=1%7C" not in url and "pageids=1|" not in url:
            return {"query": {"pages": []}}
        return {
            "query": {"pages": [
                {
                    "pageid": 1,
                    "title": "Le train du matin",
                    "revisions": [{"revid": 888001, "timestamp": "2026-12-20T10:00:00Z"}],
                    "categories": [{"title": "Catégorie:Transport"}],
                    "extract": long_text,
                },
            ]},
        }

    out = fetch_wikinews(tmp_path, DAY, limit=22, fetch_json=fake_json, delay=0)
    assert out == tmp_path / "wikinews" / "2026-12-19" / "articles.json"
    # 2 categorymember pages + 2 extract batches (20 + 2)
    assert len(calls) == 4
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["wikinews"]["licence"] == "CC BY-SA 4.0"

    excerpts = wikinews_excerpts(out, lex, level="A1", theme="transports", limit=5)
    assert len(excerpts) == 1
    assert excerpts[0].url == "https://fr.wikinews.org/w/index.php?oldid=888001"
    assert "Ignored source" not in excerpts[0].text
    assert 140 <= excerpts[0].words <= 300


def test_lingualibre_matching_and_yaml_patch(tmp_path: Path) -> None:
    from tcf.content.schemas import VocabItem
    from tcf.sources.lingualibre import (
        find_lingualibre_audio,
        normalize_commons_licence,
        parse_ll_filename,
        patch_vocab_yaml_audio,
    )

    assert normalize_commons_licence("CC0") == "CC0-1.0"
    assert normalize_commons_licence("CC BY 4.0") == "CC-BY-4.0"
    assert normalize_commons_licence("CC BY-SA 4.0") == "CC-BY-SA-4.0"
    assert normalize_commons_licence("CC BY-SA 3.0") is None
    assert normalize_commons_licence("CC BY-NC 4.0") is None
    assert parse_ll_filename("File:LL-Q150 (fra)-Sartus85-le_chat.wav") == ("Sartus85", "le chat")

    def fake_commons(_url: str) -> dict[str, object]:
        return {
            "query": {"pages": [
                {
                    "title": "File:LL-Q150 (fra)-OldUser-chat.wav",
                    "videoinfo": [{
                        "url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/LL-old.wav",
                        "extmetadata": {"LicenseShortName": {"value": "CC BY-SA 3.0"}},
                    }],
                },
                {
                    "title": "File:LL-Q150 (fra)-Sartus85-chat.wav",
                    "videoinfo": [{
                        "url": "https://upload.wikimedia.org/wikipedia/commons/1/12/LL-Q150_(fra)-Sartus85-chat.wav",
                        "extmetadata": {"LicenseShortName": {"value": "CC BY-SA 4.0"}},
                    }],
                },
                {
                    "title": "File:LL-Q150 (fra)-Poslovitch-chat.wav",
                    "videoinfo": [{
                        "url": "https://upload.wikimedia.org/wikipedia/commons/3/34/LL-Q150_(fra)-Poslovitch-chat.wav",
                        "derivatives": [{
                            "type": "audio/mpeg",
                            "src": "//upload.wikimedia.org/wikipedia/commons/"
                                   "transcoded/3/34/chat.mp3",
                        }],
                        "extmetadata": {"LicenseShortName": {"value": "CC0 1.0"}},
                    }],
                },
            ]},
        }

    ref = find_lingualibre_audio("le chat", fetch_json=fake_commons)
    assert ref is not None
    assert ref.author == "Poslovitch"
    assert ref.licence == "CC0-1.0"
    assert ref.url == "https://upload.wikimedia.org/wikipedia/commons/transcoded/3/34/chat.mp3"

    yaml_file = tmp_path / "vocab.yaml"
    yaml_file.write_text(
        "# comment kept\n"
        "kind: vocab\n"
        "items:\n"
        '  - {id: vo-a2-1, fr: "le chat", vi: "con mèo", pos: noun, gender: m, '
        'level: A2, theme: "quotidien"}\n',
        encoding="utf-8",
    )
    assert patch_vocab_yaml_audio(yaml_file, {"vo-a2-1": ref}) == 1
    content = yaml_file.read_text(encoding="utf-8")
    assert "# comment kept" in content
    import yaml

    data = yaml.safe_load(content)
    item = VocabItem.model_validate(data["items"][0])
    assert item.audio == ref


def test_common_voice_dir_and_tar_loader(tmp_path: Path, lex: Lexicon) -> None:
    from tcf.audio.builder import human_key
    from tcf.content.schemas import DictationItem
    from tcf.sources.common_voice import build_common_voice_pack, common_voice_candidates

    cv_dir = tmp_path / "cv"
    clips = cv_dir / "clips"
    clips.mkdir(parents=True)
    header = "client_id\tpath\tsentence\tup_votes\tdown_votes\taccents\n"
    rows = [
        ("u1", "c1.mp3", "Le chat mange dans la maison.", "3", "0", "France"),
        ("u2", "c2.mp3", "Le train part à midi demain.", "2", "0", "Québec"),
        ("u3", "c3.mp3", "Il va au train demain matin.", "2", "0", "France"),
        ("u4", "c4.mp3", "La salle est fermée lundi matin.", "2", "0", "Belgique"),
        ("u5", "c5.mp3", "Le chat mange.", "5", "0", "France"),  # too short
        ("u6", "c6.mp3", "Le petit chat mange la maison.", "1", "0", "France"),  # low votes
    ]
    (cv_dir / "validated.tsv").write_text(
        header + "".join("\t".join(r) + "\n" for r in rows), encoding="utf-8"
    )
    for _, name, *_ in rows:
        (clips / name).write_bytes(b"ID3" + name.encode())

    quebec = common_voice_candidates(cv_dir, lex, "A1", None, 10, accent="québec")
    assert [c.clip_path for c in quebec] == ["c2.mp3"]

    audio_dir = tmp_path / "audio"
    out_yaml = tmp_path / "content-local" / "dictation" / "cv.yaml"
    count = build_common_voice_pack(
        cv_dir, lex, audio_dir, out_yaml, level="A1", dictations=2, sentences_per_dictation=4,
        day=DAY,
    )
    assert count == 1
    assert (audio_dir / f"{human_key('common-voice://c1.mp3')}.mp3").is_file()
    import yaml

    parsed = yaml.safe_load(out_yaml.read_text(encoding="utf-8"))
    item = DictationItem.model_validate(parsed["items"][0])
    assert len(item.sentences) == 4
    assert item.source is not None and item.source.licence == "CC0-1.0"

    tar_path = tmp_path / "cv.tar.gz"
    with tarfile.open(tar_path, "w:gz") as tf:
        tf.add(cv_dir / "validated.tsv", arcname="fr/validated.tsv")
        for _, name, *_ in rows[:4]:
            tf.add(clips / name, arcname=f"fr/clips/{name}")
    from_tar = common_voice_candidates(tar_path, lex, "A1", None, 10)
    assert len(from_tar) == 4


def test_content_gaps_and_source_targets(tmp_path: Path) -> None:
    from tcf.content.importer import load_packs
    from tcf.sources.gaps import analyze_content_gaps, gap_targets_for_source
    from tests.test_schemas_v2 import _pack

    _pack(tmp_path, "grammar_notes", [
        {"id": "gn-a2-1", "level": "A2", "title": "A", "body_md": "B"},
        {"id": "gn-b2-1", "level": "B2", "title": "A", "body_md": "B"},
    ])
    _pack(tmp_path, "path", [{
        "id": "u-a2-1", "level": "A2", "order": 1, "title_vi": "Đi lại",
        "grammar_note_ids": ["gn-a2-1"], "theme": "transports",
    }, {
        "id": "u-b2-1", "level": "B2", "order": 1, "title_vi": "Môi trường",
        "grammar_note_ids": ["gn-b2-1"], "theme": "environnement",
    }])
    _pack(tmp_path, "vocab", [{
        "id": "vo-a2-1", "fr": "le train", "vi": "tàu", "pos": "noun", "gender": "m",
        "level": "A2", "theme": "transports",
    }])
    report = analyze_content_gaps(load_packs(tmp_path))
    assert report.vocab_total == 1 and report.vocab_missing_human_audio == 1
    assert any(g.unit_id == "u-a2-1" and g.kind == "reading" and g.deficit == 2
               for g in report.unit_gaps)
    wn_targets = gap_targets_for_source(report, "wikinews", max_pairs=3)
    assert wn_targets == [("B2", "environnement")]
    sp_targets = gap_targets_for_source(report, "service-public", max_pairs=2)
    assert set(sp_targets) == {("A2", "transports"), ("B2", "environnement")}
