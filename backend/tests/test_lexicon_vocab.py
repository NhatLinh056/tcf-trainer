"""Non-DB unit tests for lemmatized vocab lookup, lexicon API, and personal audio helper."""

import io
import wave
from pathlib import Path

from fastapi.testclient import TestClient

from tcf.audio.builder import audio_key, ensure_vocab_audio, piper_voice_ready
from tcf.config import Settings
from tcf.content.models import VocabEntry
from tcf.main import create_app
from tcf.sources.lexicon import Lexicon
from tcf.vocab.router import suggested_french_form
from tcf.vocab.service import match_entries


def _entry(entry_id: str, fr: str) -> VocabEntry:
    return VocabEntry(
        id=entry_id, fr=fr, vi="", pos="other", level="A2", theme="t", source="content", active=True
    )


def _sample_lexicon(tmp_path: Path) -> Path:
    path = tmp_path / "lexicon.tsv"
    path.write_text(
        "form\tlemma\tlevel\tfreq\tipa\tpos\tgender\tverb_info\n"
        "mangeons\tmanger\tA1\t80\tmɑ̃ʒɔ̃\tVER\t\tind:pre:1,imp:pre:1\n"
        "manger\tmanger\tA1\t80\tmɑ̃ʒe\tVER\t\tinf\n"
        "logements\tlogement\tA2\t20\tlɔʒəmɑ̃\tNOM\tm\t\n"
        "logement\tlogement\tA2\t20\tlɔʒəmɑ̃\tNOM\tm\t\n"
        "inscrit\tinscrire\tB1\t15\tɛ̃skʁi\tVER\t\tind:pre:3\n"
        "inscrire\tinscrire\tB1\t15\tɛ̃skʁiʁ\tVER\t\tinf\n"
        "emplois\temploi\tA2\t30\tɑ̃plwa\tNOM\tm\t\n"
        "emploi\temploi\tA2\t30\tɑ̃plwa\tNOM\tm\t\n",
        encoding="utf-8",
    )
    return path


def test_match_entries_exact_elision_lemma_and_reflexive(tmp_path: Path) -> None:
    lex = Lexicon.load(_sample_lexicon(tmp_path))
    entries = [
        _entry("vo-manger", "manger"),
        _entry("vo-logement", "le logement"),
        _entry("vo-inscrire", "s'inscrire"),
        _entry("vo-emploi", "l'emploi"),
    ]
    assert [e.id for e in match_entries(entries, "Logement")] == ["vo-logement"]
    assert [e.id for e in match_entries(entries, "d'emploi")] == ["vo-emploi"]
    assert [e.id for e in match_entries(entries, "mangeons", lex)] == ["vo-manger"]
    assert [e.id for e in match_entries(entries, "logements", lex)] == ["vo-logement"]
    assert [e.id for e in match_entries(entries, "s'inscrit", lex)] == ["vo-inscrire"]
    assert [e.id for e in match_entries(entries, "d'emplois", lex)] == ["vo-emploi"]
    assert match_entries(entries, "inconnu", lex) == []


def test_suggested_french_form() -> None:
    assert suggested_french_form("logement", "noun", "m") == "le logement"
    assert suggested_french_form("maison", "noun", "f") == "la maison"
    assert suggested_french_form("emploi", "noun", "m") == "l'emploi"
    assert suggested_french_form("hôtel", "noun", "m") == "hôtel"
    assert suggested_french_form("manger", "verb", None) == "manger"


def test_lexicon_endpoint(tmp_path: Path) -> None:
    _sample_lexicon(tmp_path)
    app = create_app(Settings(data_dir=tmp_path))
    with TestClient(app) as client:
        res = client.get("/api/vocab/lexicon", params={"word": "mangeons"})
        assert res.status_code == 200
        assert res.json() == {
            "form": "mangeons",
            "lemma": "manger",
            "ipa": "mɑ̃ʒɔ̃",
            "lemma_ipa": "mɑ̃ʒe",
            "pos": "verb",
            "pos_raw": "VER",
            "gender": None,
            "level": "A1",
            "verb_info": "ind:pre:1,imp:pre:1",
            "suggested_fr": "manger",
        }
        noun = client.get("/api/vocab/lexicon", params={"word": "logements"}).json()
        assert noun["suggested_fr"] == "le logement"
        assert noun["gender"] == "m"
        assert client.get("/api/vocab/lexicon", params={"word": "inconnu"}).json() is None


def test_lexicon_endpoint_when_file_missing(tmp_path: Path) -> None:
    app = create_app(Settings(data_dir=tmp_path))
    with TestClient(app) as client:
        res = client.get("/api/vocab/lexicon", params={"word": "bonjour"})
        assert res.status_code == 200
        assert res.json() is None


class _FakeSynth:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def synthesize(self, text: str, voice: str) -> bytes:
        self.calls.append((text, voice))
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(22050)
            w.writeframes(b"\x01\x00" * 100)
        return buf.getvalue()


def test_piper_voice_ready_and_ensure_vocab_audio(tmp_path: Path) -> None:
    voices_dir = tmp_path / "voices"
    audio_dir = tmp_path / "audio"
    assert not piper_voice_ready(voices_dir)
    voices_dir.mkdir()
    (voices_dir / "fr_FR-siwis-medium.onnx").write_bytes(b"fake")
    assert piper_voice_ready(voices_dir)

    entry = _entry("pv-1", "la flânerie")
    synth = _FakeSynth()
    key = ensure_vocab_audio(entry, synth, audio_dir)
    assert key == audio_key("f1", "la flânerie")
    assert entry.audio_key == key
    assert (audio_dir / f"{key}.wav").is_file()
    assert len(synth.calls) == 1

    # Reuses cached file without synthesizing again.
    ensure_vocab_audio(entry, synth, audio_dir)
    assert len(synth.calls) == 1
