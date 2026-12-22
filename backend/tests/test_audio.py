import io
import wave
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tcf.audio.builder import audio_key, build_audio, concat_wav, script_key
from tcf.config import Settings
from tcf.content.models import Dictation, Question, VocabEntry
from tcf.db import get_session
from tcf.main import create_app
from tests.helpers import seed_fixture_content

RATE = 22050


def wav_bytes(samples: int, rate: int = RATE) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x01\x00" * samples)
    return buffer.getvalue()


def frames(data: bytes) -> int:
    with wave.open(io.BytesIO(data), "rb") as w:
        return w.getnframes()


class FakeSynth:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def synthesize(self, text: str, voice: str) -> bytes:
        self.calls.append((text, voice))
        return wav_bytes(1000)


def test_concat_inserts_pause() -> None:
    out = concat_wav([wav_bytes(1000), wav_bytes(500), wav_bytes(200)], pause_ms=400)
    assert frames(out) == 1700 + 2 * int(0.4 * RATE)


def test_concat_rejects_mixed_rates() -> None:
    with pytest.raises(ValueError):
        concat_wav([wav_bytes(100, 22050), wav_bytes(100, 16000)])


def test_key_changes_with_text_and_voice() -> None:
    assert audio_key("f1", "Bonjour") != audio_key("f1", "Bonsoir")
    assert audio_key("f1", "Bonjour") != audio_key("m1", "Bonjour")
    assert len(audio_key("f1", "Bonjour")) == 16
    turns = [{"voice": "f1", "text": "A"}, {"voice": "m1", "text": "B"}]
    assert script_key(turns) != script_key(list(reversed(turns)))


def test_build_generates_then_skips_existing(session: Session, tmp_path: Path) -> None:
    seed_fixture_content(session)
    synth = FakeSynth()
    first = build_audio(session, synth, tmp_path)
    # 1 listening question (2 turns) + 2 dictation sentences + 3 vocab words
    assert first.generated == 1 + 2 + 3
    question = session.get(Question, "li-b1-0001")
    assert question is not None and question.audio_key
    assert frames((tmp_path / f"{question.audio_key}.wav").read_bytes()) == (
        2000 + int(0.4 * RATE)
    )
    dictation = session.get(Dictation, "di-a2-0001")
    assert dictation is not None and all(dictation.audio_keys)
    word = session.get(VocabEntry, "vo-a2-logement-0001")
    assert word is not None and word.audio_key

    second = build_audio(session, FakeSynth(), tmp_path)
    assert (second.generated, second.skipped) == (0, 6)


def test_build_regenerates_after_text_change(session: Session, tmp_path: Path) -> None:
    seed_fixture_content(session)
    build_audio(session, FakeSynth(), tmp_path)
    dictation = session.get(Dictation, "di-a2-0001")
    assert dictation is not None
    old = dictation.audio_keys[0]
    dictation.sentences = ["Une autre phrase.", dictation.sentences[1]]
    session.flush()
    report = build_audio(session, FakeSynth(), tmp_path)
    assert report.generated == 1
    assert dictation.audio_keys[0] != old


@pytest.fixture()
def audio_client(session: Session, tmp_path: Path) -> Iterator[TestClient]:
    app = create_app(Settings(audio_dir=tmp_path))

    def override() -> Iterator[Session]:
        yield session

    app.dependency_overrides[get_session] = override
    with TestClient(app) as c:
        yield c


def test_audio_served_after_build(
    audio_client: TestClient, session: Session, tmp_path: Path
) -> None:
    seed_fixture_content(session)
    build_audio(session, FakeSynth(), tmp_path)
    question = session.get(Question, "li-b1-0001")
    assert question is not None
    response = audio_client.get(f"/audio/{question.audio_key}.wav")
    assert response.status_code == 200
    assert response.headers["content-type"] in ("audio/wav", "audio/x-wav")


class BatchSynth(FakeSynth):
    def __init__(self) -> None:
        super().__init__()
        self.batches: list[tuple[str, list[str]]] = []

    def synthesize_many(self, texts: list[str], voice: str) -> list[bytes]:
        self.batches.append((voice, texts))
        return [wav_bytes(1000) for _ in texts]


def test_build_batches_per_voice(session: Session, tmp_path: Path) -> None:
    seed_fixture_content(session)
    synth = BatchSynth()
    report = build_audio(session, synth, tmp_path)
    assert report.generated == 6
    assert synth.calls == []  # everything went through synthesize_many
    voices = sorted(v for v, _ in synth.batches)
    assert voices == ["f1", "m1"]
    f1_texts = dict(synth.batches)["f1"]
    assert "le loyer" in f1_texts and "Tu as fini le rapport pour demain ?" in f1_texts


def test_human_audio_downloaded_once(session: Session, tmp_path: Path) -> None:
    refs = [{"url": f"https://tatoeba.org/audio/download/{i}", "licence": "CC-BY-SA-4.0",
             "author": "vlecomte"} for i in (1, 2)]
    session.add(Dictation(id="di-a2-9001", level="A2", topic="t", title="T", voice="f1",
                          sentences=["Une phrase.", "Deux phrases."], audio_keys=[None, None],
                          audio_refs=refs, active=True))
    session.flush()
    fetched: list[str] = []

    def fake_fetch(url: str) -> bytes:
        fetched.append(url)
        return b"ID3fake-mp3"

    synth = FakeSynth()
    report = build_audio(session, synth, tmp_path, fetch_audio=fake_fetch, delay=0)
    build_audio(session, synth, tmp_path, fetch_audio=fake_fetch, delay=0)
    assert fetched == [r["url"] for r in refs]
    assert report.downloaded == 2
    assert ("Une phrase.", "f1") not in synth.calls
    d = session.get(Dictation, "di-a2-9001")
    assert d is not None and all(k and k.startswith("h-") for k in d.audio_keys)
    assert (tmp_path / f"{d.audio_keys[0]}.mp3").read_bytes() == b"ID3fake-mp3"


def test_failed_download_is_retried_then_skipped(session: Session, tmp_path: Path) -> None:
    """A flaky or dead recording URL never aborts the build: retry, then report and go on."""
    refs = [{"url": f"https://tatoeba.org/audio/download/{i}", "licence": "CC-BY-SA-4.0",
             "author": "vlecomte"} for i in (1, 2, 3)]
    session.add(Dictation(id="di-a2-9002", level="A2", topic="t", title="T", voice="f1",
                          sentences=["Un.", "Deux.", "Trois."], audio_keys=[None] * 3,
                          audio_refs=refs, active=True))
    session.flush()
    calls: list[str] = []

    def flaky(url: str) -> bytes:
        calls.append(url)
        if url.endswith("/1") and calls.count(url) == 1:
            raise ConnectionError("Remote end closed connection without response")
        if url.endswith("/2"):
            raise ConnectionError("gone")
        return b"ID3ok"

    report = build_audio(session, FakeSynth(), tmp_path, fetch_audio=flaky, delay=0)
    assert report.downloaded == 2
    assert report.failed == [refs[1]["url"]]
    assert calls.count(refs[1]["url"]) == 3
    d = session.get(Dictation, "di-a2-9002")
    assert d is not None and all(k and k.startswith("h-") for k in d.audio_keys)


def test_audio_url_mp3(tmp_path: Path) -> None:
    from tcf.audio.urls import audio_url_for

    (tmp_path / "h-abc.mp3").write_bytes(b"x")
    (tmp_path / "k1.wav").write_bytes(b"x")
    assert audio_url_for("h-abc", tmp_path) == "/audio/h-abc.mp3"
    assert audio_url_for("k1", tmp_path) == "/audio/k1.wav"
    assert audio_url_for("missing", tmp_path) is None


def test_note_examples_get_audio(session: Session, tmp_path: Path) -> None:
    from tcf.content.models import GrammarNote

    session.add(GrammarNote(id="gn-x", level="B1", title="T", body_md="B", active=True,
                            examples=[{"fr": "Il faut que tu viennes.", "vi": "Bạn phải đến."}]))
    session.flush()
    synth = FakeSynth()
    build_audio(session, synth, tmp_path)
    note = session.get(GrammarNote, "gn-x")
    assert note is not None
    key = note.examples[0]["audio_key"]
    assert key == audio_key("f1", "Il faut que tu viennes.")
    assert (tmp_path / f"{key}.wav").is_file()


def test_vocab_human_audio_downloaded_beside_tts(session: Session, tmp_path: Path) -> None:
    """A word with a real recording keeps its generated audio and gets the recording too."""
    from tcf.audio.builder import human_key

    ref = {"url": "https://upload.wikimedia.org/x/pain.wav.mp3", "licence": "CC0-1.0",
           "author": "Speaker A"}
    session.add(VocabEntry(id="vo-a2-x-9001", fr="le pain", vi="bánh mì", audio_ref=ref,
                           source="content", active=True))
    session.flush()
    fetched: list[str] = []

    def fake_fetch(url: str) -> bytes:
        fetched.append(url)
        return b"ID3pain"

    build_audio(session, FakeSynth(), tmp_path, fetch_audio=fake_fetch, delay=0)
    report = build_audio(session, FakeSynth(), tmp_path, fetch_audio=fake_fetch, delay=0)
    assert fetched == [ref["url"]]
    assert report.downloaded == 0
    assert (tmp_path / f"{human_key(ref['url'])}.mp3").read_bytes() == b"ID3pain"
    entry = session.get(VocabEntry, "vo-a2-x-9001")
    assert entry is not None and (tmp_path / f"{entry.audio_key}.wav").is_file()


def test_vocab_entry_offers_the_recording_with_its_credit(
    audio_client: TestClient, session: Session, tmp_path: Path
) -> None:
    from tcf.audio.builder import human_key

    ref = {"url": "https://upload.wikimedia.org/x/pain.wav.mp3", "licence": "CC-BY-SA-4.0",
           "author": "Speaker A"}
    session.add(VocabEntry(id="vo-a2-x-9001", fr="le pain", vi="bánh mì", audio_ref=ref,
                           source="content", active=True))
    missing = {**ref, "url": "https://upload.wikimedia.org/x/not-downloaded.mp3"}
    session.add(VocabEntry(id="vo-a2-x-9002", fr="le pain de mie", vi="bánh mì gối",
                           audio_ref=missing, source="content", active=True))
    session.flush()
    (tmp_path / f"{human_key(ref['url'])}.mp3").write_bytes(b"ID3")
    items = {e["id"]: e for e in
             audio_client.get("/api/vocab/entries", params={"q": "pain"}).json()["items"]}
    assert items["vo-a2-x-9001"]["human_audio"] == {
        "url": f"/audio/{human_key(ref['url'])}.mp3", "author": "Speaker A",
        "licence": "CC-BY-SA-4.0"}
    assert items["vo-a2-x-9002"]["human_audio"] is None


def test_rate_limited_download_waits_as_told_and_keeps_trying(
    session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Wikimedia answers 429 with Retry-After: wait that long, without giving up after 3 tries."""
    from tcf.audio import builder
    from tcf.audio.builder import RateLimited

    waits: list[float] = []
    monkeypatch.setattr(builder.time, "sleep", waits.append)
    ref = {"url": "https://upload.wikimedia.org/x/pain.wav.mp3", "licence": "CC0-1.0",
           "author": "Speaker A"}
    session.add(VocabEntry(id="vo-a2-x-9001", fr="le pain", vi="bánh mì", audio_ref=ref,
                           source="content", active=True))
    session.flush()
    answers = iter([RateLimited(7.0)] * 5)

    def limited(url: str) -> bytes:
        error = next(answers, None)
        if error:
            raise error
        return b"ID3pain"

    report = build_audio(session, FakeSynth(), tmp_path, fetch_audio=limited, delay=0)
    assert report.downloaded == 1 and report.failed == []
    assert waits.count(7.0) == 5


def test_user_agent_names_a_contact_only_when_one_is_configured() -> None:
    from tcf.audio.builder import user_agent

    assert "@" not in user_agent(None)
    assert user_agent("learner@example.org").startswith(
        "TCFTrainer/0.1 (personal French study app run locally; low volume; "
        "learner@example.org)")


def test_build_generates_audio_for_personal_vocab(session: Session, tmp_path: Path) -> None:
    session.add(VocabEntry(
        id="pv-9001", fr="la flânerie", vi="dạo chơi", pos="noun", level="B2",
        theme="personnel", source="personal", active=True,
    ))
    session.flush()
    report = build_audio(session, FakeSynth(), tmp_path)
    assert report.generated == 1
    entry = session.get(VocabEntry, "pv-9001")
    assert entry is not None and entry.audio_key
    assert (tmp_path / f"{entry.audio_key}.wav").is_file()
