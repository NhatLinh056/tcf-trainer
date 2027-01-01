"""Menu badges: one cheap count per list, always equal to what the list pages show."""

from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tcf.content.models import Question, QuestionBookmark, VocabEntry
from tcf.practice.models import Attempt
from tcf.vocab import srs
from tcf.vocab.models import VocabCard
from tests.helpers import make_questions, seed_fixture_content

DAY = date(2027, 1, 10)


def _attempt(session: Session, qid: str, correct: bool, day: date = DAY,
             mode: str = "practice") -> None:
    session.add(Attempt(question_id=qid, chosen=0, correct=correct, mode=mode, day=day))
    session.flush()


def test_counts_are_zero_for_a_new_learner(client: TestClient) -> None:
    assert client.get("/api/review-counts").json() == {"vocab": 0, "mistakes": 0, "bookmarks": 0}


def test_counts_equal_the_length_of_each_list(client: TestClient, session: Session) -> None:
    seed_fixture_content(session)
    wrong, fixed, wrong_again, placement, retired = make_questions(session, "structures", "B1", 5)
    _attempt(session, wrong, False)
    _attempt(session, fixed, False, DAY - timedelta(days=9))
    _attempt(session, fixed, True, DAY - timedelta(days=7))
    _attempt(session, fixed, True)
    _attempt(session, wrong_again, True, DAY - timedelta(days=1))
    _attempt(session, wrong_again, False)
    _attempt(session, placement, False, mode="placement")
    _attempt(session, retired, False)
    for qid in (wrong, retired):
        session.add(QuestionBookmark(question_id=qid, note="", day=DAY))
    question = session.get(Question, retired)
    assert question is not None
    question.active = False
    now = datetime.now(UTC)
    for entry, due in zip(session.query(VocabEntry).limit(2),
                          (now - timedelta(hours=1), now + timedelta(days=3)), strict=True):
        session.add(VocabCard(entry_id=entry.id, card=srs.new_card(due), due=due))
    session.flush()

    counts = client.get("/api/review-counts").json()

    assert counts == {"vocab": 1, "mistakes": 2, "bookmarks": 1}
    assert counts["mistakes"] == len(client.get("/api/practice/mistakes").json())
    assert counts["bookmarks"] == len(client.get("/api/bookmarks").json())


def test_mistakes_list_can_return_every_mistake(client: TestClient, session: Session) -> None:
    for qid in make_questions(session, "structures", "B1", 130):
        _attempt(session, qid, False)
    rows = client.get("/api/practice/mistakes", params={"limit": 1000}).json()
    assert len(rows) == 130 == client.get("/api/review-counts").json()["mistakes"]
