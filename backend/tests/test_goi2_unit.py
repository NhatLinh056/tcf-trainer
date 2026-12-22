"""Non-DB + SQLite in-memory unit tests for Package 2: bookmarks, custom filters, cloze."""

import importlib.util
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from tcf.backup.router import export_backup, restore_backup
from tcf.config import Settings
from tcf.content.models import Dictation, GrammarNote, Passage, Question, VocabEntry
from tcf.content.router import (
    BookmarkIn,
    delete_bookmark,
    get_question,
    list_bookmarks,
    upsert_bookmark,
)
from tcf.db import Base, get_session
from tcf.dictation.cloze import build_cloze, grade_cloze
from tcf.dictation.models import DictationAttempt
from tcf.dictation.router import ClozeCheckIn, check_cloze, get_cloze
from tcf.main import create_app
from tcf.planner.service import practice_filters, select_items
from tcf.practice.models import Attempt
from tcf.profile.models import Profile


def _sqlite_session() -> Session:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False)()


def _seed(session: Session) -> None:
    session.add(
        Profile(
            id=1, target_level="B2", exam_date=None, daily_minutes=45,
            ignore_punct=True, ignore_accents=False, placement_done=True,
        )
    )
    session.add(
        GrammarNote(
            id="gn-subjonctif", level="B1", title="Le subjonctif",
            body_md="Note", category="grammar", order=1, examples=[], active=True,
        )
    )
    session.add(
        Passage(
            id="re-b2-p1", level="B2", topic="travail", format="email",
            title="Objet : test", text="Texte de test.", split="practice", active=True,
        )
    )
    session.add_all([
        Question(
            id="st-b1-1", section="structures", level="B1", topic="travail",
            prompt="P1", options=["a", "b", "c", "d"], answer=0,
            explanation_vi="e", grammar_note_id="gn-subjonctif",
            difficulty=350.0, split="practice", active=True,
        ),
        Question(
            id="st-b2-1", section="structures", level="B2", topic="travail",
            prompt="P2", options=["a", "b", "c", "d"], answer=1,
            explanation_vi="e", grammar_note_id="gn-subjonctif",
            difficulty=450.0, split="practice", active=True,
        ),
        Question(
            id="li-b2-1", section="listening", level="B2", topic="santé",
            format="voicemail", prompt="P3", options=["a", "b", "c", "d"], answer=2,
            explanation_vi="e", difficulty=450.0, split="practice", active=True,
        ),
        Question(
            id="re-b2-p1-q1", section="reading", level="B2", topic="travail",
            passage_id="re-b2-p1", format="email", prompt="Q1",
            options=["a", "b", "c", "d"], answer=0,
            explanation_vi="e", difficulty=450.0, split="practice", active=True,
        ),
    ])
    session.add(
        VocabEntry(
            id="vo-demain", fr="demain", vi="ngày mai", pos="adv", gender=None,
            level="A2", theme="quotidien", source="content", active=True,
        )
    )
    session.add(
        Dictation(
            id="di-b1-1", level="B1", topic="voyage", title="Le départ",
            voice="f1",
            sentences=["Nous partirons demain matin, mais le train arrivera en retard."],
            audio_keys=[None], split="practice", active=True,
        )
    )
    session.add(
        Attempt(
            question_id="st-b2-1", chosen=0, correct=False,
            mode="practice", day=date(2027, 1, 10),
        )
    )
    session.commit()


def test_build_cloze_deterministic_elision_and_grading() -> None:
    sentence = "L'entreprise accepte cependant de reporter la réunion à demain."
    spec1 = build_cloze(sentence, seed="di-1:0", level="B1")
    spec2 = build_cloze(sentence, seed="di-1:0", level="B1")
    assert spec1 == spec2
    assert len(spec1.answers) == 3
    # Priority connectors/time words must be blanked before articles.
    assert "cependant" in spec1.answers or "demain" in spec1.answers

    short = build_cloze("Il arrive bientôt.", seed="s:0", level="A2")
    assert len(short.answers) == 2

    long_b2 = build_cloze(
        "Bien que la météo reste mauvaise depuis lundi matin, "
        "nous organiserons néanmoins une sortie culturelle avec vingt étudiants inscrits.",
        seed="b2:0",
        level="B2",
    )
    assert len(long_b2.answers) == 4

    elision = build_cloze("L'été arrive bientôt.", seed="e:0", level="B1")
    reconstructed = "".join(
        seg.text if seg.kind == "text" else seg.expected for seg in elision.segments
    )
    assert reconstructed == "L'été arrive bientôt."
    assert all("'" not in ans for ans in elision.answers)

    results_strict, acc_strict = grade_cloze(elision, elision.answers, ignore_accents=False)
    assert acc_strict == 1.0
    assert all(r[3] for r in results_strict)

    accent_spec = build_cloze("Il arrivera bientôt demain.", seed="a:0", level="B1")
    wrong_accent = [w.replace("ô", "o") for w in accent_spec.answers]
    if wrong_accent != accent_spec.answers:
        assert grade_cloze(accent_spec, wrong_accent, ignore_accents=False)[1] < 1.0
        assert grade_cloze(accent_spec, wrong_accent, ignore_accents=True)[1] == 1.0


def test_bookmarks_crud_and_backup_roundtrip() -> None:
    session = _sqlite_session()
    _seed(session)
    settings = Settings(audio_dir=Path("data/audio"), data_dir=Path("data/missing-dir"))

    q_before = get_question("st-b2-1", session, settings)
    assert q_before.bookmarked is False
    assert q_before.bookmark_note is None

    upsert_bookmark("st-b2-1", BookmarkIn(note="Bẫy subjonctif", day=date(2027, 1, 11)), session)
    q_after = get_question("st-b2-1", session, settings)
    assert q_after.bookmarked is True
    assert q_after.bookmark_note == "Bẫy subjonctif"

    items = list_bookmarks(session, section="structures", level="B2")
    assert len(items) == 1
    assert items[0].grammar_note_title == "Le subjonctif"

    backup = export_backup(session)
    assert len(backup.question_bookmarks) == 1
    assert backup.question_bookmarks[0].note == "Bẫy subjonctif"

    # Legacy backup without question_bookmarks still parses and clears bookmarks.
    raw = backup.model_dump()
    raw.pop("question_bookmarks")
    from tcf.backup.router import Backup

    legacy = Backup.model_validate(raw)
    assert legacy.question_bookmarks == []
    restore_backup(backup, session)
    assert len(list_bookmarks(session)) == 1

    delete_bookmark("st-b2-1", session)
    assert list_bookmarks(session) == []


def test_custom_practice_filters_and_select_items() -> None:
    session = _sqlite_session()
    _seed(session)
    upsert_bookmark("st-b2-1", BookmarkIn(note="Khó", day=date(2027, 1, 11)), session)
    upsert_bookmark("re-b2-p1-q1", BookmarkIn(note="Email hay", day=date(2027, 1, 11)), session)

    st_filters = practice_filters(session, "structures")
    assert st_filters["formats"] == []
    assert st_filters["unseen_count"] == 1
    assert st_filters["mistake_count"] == 1
    assert st_filters["bookmarked_count"] == 1
    assert [b["value"] for b in st_filters["levels"]] == ["B1", "B2"]

    assert select_items(
        session, "structures", 10, date(2027, 1, 11), level="B2", status="mistakes"
    ) == ["st-b2-1"]
    assert select_items(
        session, "structures", 10, date(2027, 1, 11), level="B1", status="unseen"
    ) == ["st-b1-1"]
    assert select_items(
        session, "reading", 10, date(2027, 1, 11), fmt="email", status="bookmarked"
    ) == ["re-b2-p1-q1"]
    assert select_items(
        session, "listening", 10, date(2027, 1, 11), fmt="voicemail", level="B2"
    ) == ["li-b2-1"]


def test_cloze_endpoints_hide_answers_then_finalize() -> None:
    session = _sqlite_session()
    _seed(session)
    settings = Settings(audio_dir=Path("data/audio"), data_dir=Path("data/missing-dir"))

    prompt = get_cloze("di-b1-1", 0, session, hint=False)
    assert prompt.blank_count == 3
    assert all(p.first_letter is None for p in prompt.parts if p.kind == "blank")

    hinted = get_cloze("di-b1-1", 0, session, hint=True)
    assert all(p.first_letter for p in hinted.parts if p.kind == "blank")

    spec = build_cloze(
        "Nous partirons demain matin, mais le train arrivera en retard.",
        seed="di-b1-1:0",
        level="B1",
    )
    wrong_answers = ["xxx" if i == 0 else w for i, w in enumerate(spec.answers)]
    res1 = check_cloze(
        "di-b1-1", 0, ClozeCheckIn(answers=wrong_answers, day=date(2027, 1, 11)), session, settings
    )
    assert res1.perfect is False
    assert res1.expected is None
    assert all(r.expected is None for r in res1.results)

    res2 = check_cloze(
        "di-b1-1", 0, ClozeCheckIn(answers=spec.answers, day=date(2027, 1, 11)), session, settings
    )
    assert res2.perfect is True
    assert res2.expected == "Nous partirons demain matin, mais le train arrivera en retard."
    assert res2.accuracy is not None and res2.accuracy < 1.0
    stored = session.query(DictationAttempt).all()
    assert len(stored) == 1 and stored[0].final is True


def test_migration_0005_structure() -> None:
    mig_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "0005_question_bookmarks.py"
    )
    spec = importlib.util.spec_from_file_location("mig0005", mig_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.revision == "0005"
    assert mod.down_revision == "0004"
    assert callable(mod.upgrade) and callable(mod.downgrade)


def test_http_endpoints_smoke() -> None:
    session = _sqlite_session()
    _seed(session)
    app = create_app(Settings(audio_dir=Path("data/audio"), data_dir=Path("data/missing-dir")))
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as client:
        r_put = client.put(
            "/api/questions/st-b2-1/bookmark",
            json={"note": "Check nuance", "day": "2027-01-12"},
        )
        assert r_put.status_code == 200
        assert client.get("/api/bookmarks").json()[0]["question_id"] == "st-b2-1"
        r_filters = client.get("/api/practice/filters?section=structures")
        assert r_filters.status_code == 200
        assert r_filters.json()["bookmarked_count"] == 1
        r_next = client.get(
            "/api/practice/next?section=structures&day=2027-01-12&level=B2&status=bookmarked"
        )
        assert r_next.status_code == 200
        assert r_next.json()["item_ids"] == ["st-b2-1"]
        assert client.delete("/api/questions/st-b2-1/bookmark").status_code == 204
