"""Test helpers shared by several test modules."""

from pathlib import Path

from sqlalchemy.orm import Session

from tcf.content.importer import import_packs, load_packs

FIXTURES = Path(__file__).parent / "fixtures" / "content"
DAY = "2027-01-10"


def seed_fixture_content(session: Session) -> None:
    import_packs(session, load_packs(FIXTURES))


def make_questions(session: Session, section: str, level: str, n: int, start: int = 0) -> list[str]:
    """Insert ``n`` simple questions; reading questions get one passage per 3 questions."""
    from tcf.content.models import Passage, Question
    from tcf.rating import LEVEL_RATING

    ids = []
    for i in range(start, start + n):
        qid = f"{section[:2]}-{level.lower()}-gen-{i:03d}"
        passage_id = None
        if section == "reading":
            passage_id = f"re-{level.lower()}-genp-{i // 3:03d}"
            if session.get(Passage, passage_id) is None:
                session.add(Passage(id=passage_id, level=level, topic="t", format="notice",
                                    title="T", text="Texte.", active=True))
                session.flush()
        session.add(Question(
            id=qid, section=section, level=level, topic="t", prompt="?",
            options=["a", "b", "c", "d"], answer=0, explanation_vi="-",
            passage_id=passage_id, difficulty=LEVEL_RATING[level], active=True,
        ))
        ids.append(qid)
    session.flush()
    return ids
