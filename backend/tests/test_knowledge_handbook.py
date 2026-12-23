"""Tests for grammar handbook, pinning/notes, refresher quiz, linked questions & verb ref."""

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tcf.content.models import GrammarNote, Question, QuestionBookmark
from tcf.path.models import LessonView
from tcf.practice.models import Attempt


def _seed_note_and_questions(session: Session) -> None:
    session.add_all([
        GrammarNote(
            id="gn-sub",
            level="B1",
            title="Le subjonctif",
            body_md="Sau il faut que dùng subjonctif.",
            category="grammar",
            order=1,
            examples=[{"fr": "Il faut que tu viennes.", "vi": "Bạn phải đến."}],
            pitfalls_vi="Đừng dùng với espérer que.",
        ),
        GrammarNote(
            id="gn-pc",
            level="A2",
            title="Passé composé",
            body_md="Dùng avoir/être + pp.",
            category="grammar",
            order=2,
            examples=[],
            pitfalls_vi="Hợp giống số với être.",
        ),
    ])
    session.flush()
    session.add_all([
        Question(
            id="gn-sub-qc1",
            section="structures",
            level="B1",
            topic="gn-sub",
            prompt="Il faut que tu ___.",
            options=["viens", "viennes"],
            answer=1,
            explanation_vi="Subjonctif.",
            grammar_note_id="gn-sub",
            format="quick_check",
            difficulty=300.0,
        ),
        Question(
            id="gn-sub-q1",
            section="structures",
            level="B1",
            topic="gn-sub",
            prompt="Bien qu'il ___ tard, il travaille.",
            options=["est", "soit"],
            answer=1,
            explanation_vi="Bien que + subjonctif.",
            grammar_note_id="gn-sub",
            format=None,
            difficulty=350.0,
        ),
        Question(
            id="gn-pc-qc1",
            section="structures",
            level="A2",
            topic="gn-pc",
            prompt="Hier, elle ___ partie.",
            options=["a", "est"],
            answer=1,
            explanation_vi="Partir dùng être.",
            grammar_note_id="gn-pc",
            format="quick_check",
            difficulty=250.0,
        ),
    ])
    session.flush()


def test_grammar_note_pin_note_and_related_questions(
    client: TestClient, session: Session
) -> None:
    _seed_note_and_questions(session)
    session.add(LessonView(note_id="gn-sub", day=date(2026, 12, 1)))
    session.add(Attempt(
        question_id="gn-sub-q1", chosen=0, correct=False, mode="practice", day=date(2026, 12, 2)
    ))
    session.add(QuestionBookmark(
        question_id="gn-sub-q1", note="Nhớ bien que + subj", day=date(2026, 12, 2)
    ))
    session.flush()

    res = client.put(
        "/api/grammar-notes/gn-sub/bookmark",
        json={"pinned": True, "note": "Cẩn thận espérer que!", "day": "2026-12-20"},
    )
    assert res.status_code == 200
    assert res.json() == {"status": "saved", "pinned": True, "note": "Cẩn thận espérer que!"}

    listing = client.get("/api/grammar-notes").json()
    sub = next(item for item in listing if item["id"] == "gn-sub")
    assert sub["pinned"] is True
    assert sub["personal_note"] == "Cẩn thận espérer que!"
    assert sub["last_reviewed_day"] == "2026-12-01"
    assert sub["body_md"] == "Sau il faut que dùng subjonctif."
    assert sub["pitfalls_vi"] == "Đừng dùng với espérer que."
    assert sub["quick_check_count"] == 1

    detail = client.get("/api/grammar-notes/gn-sub").json()
    assert detail["pinned"] is True
    assert len(detail["related_questions"]) == 1
    rq = detail["related_questions"][0]
    assert rq["question_id"] == "gn-sub-q1"
    assert rq["wrong_count"] == 1
    assert rq["bookmarked"] is True
    assert rq["bookmark_note"] == "Nhớ bien que + subj"

    removed = client.put(
        "/api/grammar-notes/gn-sub/bookmark",
        json={"pinned": False, "note": "", "day": "2026-12-21"},
    )
    assert removed.status_code == 200
    assert removed.json()["status"] == "removed"


def test_grammar_refresher_prioritizes_stale_notes_and_updates_date(
    client: TestClient, session: Session
) -> None:
    _seed_note_and_questions(session)
    session.add_all([
        LessonView(note_id="gn-sub", day=date(2026, 11, 1)),  # stale (> 14 days)
        LessonView(note_id="gn-pc", day=date(2026, 12, 18)),  # fresh
    ])
    session.flush()

    res = client.get("/api/grammar-notes/refresher?day=2026-12-23&count=5")
    assert res.status_code == 200
    data = res.json()
    assert data["stale_note_ids"] == ["gn-sub"]
    assert data["question_ids"][0] == "gn-sub-qc1"
    assert "gn-pc-qc1" in data["question_ids"]

    done = client.post(
        "/api/grammar-notes/refresher/complete",
        json={"note_ids": ["gn-sub"], "day": "2026-12-23"},
    )
    assert done.status_code == 200
    assert done.json() == {"refreshed": 1}

    after = client.get("/api/grammar-notes/refresher?day=2026-12-23&count=5").json()
    assert after["stale_note_ids"] == []


def test_conjugation_reference_and_verb_filter(client: TestClient) -> None:
    res = client.get("/api/practice/conjugation/reference")
    assert res.status_code == 200
    tables = res.json()
    assert len(tables) == 33
    prendre = next(t for t in tables if t["infinitive"] == "prendre")
    assert len(prendre["tenses"]) == 8
    assert prendre["tenses"]["present"][0] == {"pronoun": "je", "form": "prends"}

    drills = client.get("/api/practice/conjugation?verb=prendre&count=6").json()
    assert len(drills) == 6
    assert all(d["verb"] == "prendre" for d in drills)


def test_backup_roundtrip_preserves_grammar_note_bookmarks(
    client: TestClient, session: Session
) -> None:
    _seed_note_and_questions(session)
    client.put(
        "/api/grammar-notes/gn-pc/bookmark",
        json={"pinned": True, "note": "DR MRS VANDERTRAMP", "day": "2026-12-22"},
    )
    exported = client.get("/api/backup?day=2026-12-23").json()
    assert len(exported["grammar_note_bookmarks"]) == 1
    assert exported["grammar_note_bookmarks"][0]["note_id"] == "gn-pc"

    # Remove then restore from backup.
    assert client.delete("/api/grammar-notes/gn-pc/bookmark").status_code == 204
    assert client.get("/api/grammar-notes/gn-pc").json()["pinned"] is False
    assert client.post("/api/backup", json=exported).status_code == 200

    restored = client.get("/api/grammar-notes/gn-pc").json()
    assert restored["pinned"] is True
    assert restored["personal_note"] == "DR MRS VANDERTRAMP"
