from sqlalchemy.orm import Session

from tcf.content.models import Passage, Question


def test_question_roundtrip(session: Session) -> None:
    passage = Passage(
        id="re-b1-0001", level="B1", topic="logement", format="email",
        title="Votre nouvel appartement", text="Bonjour...",
    )
    question = Question(
        id="re-b1-0001-q1", section="reading", level="B1", topic="logement",
        prompt="Que propose l'agence ?", options=["a", "b", "c", "d"], answer=2,
        explanation_vi="...", passage=passage, difficulty=350.0,
    )
    session.add(question)
    session.flush()
    session.expire_all()

    loaded = session.get(Question, "re-b1-0001-q1")
    assert loaded is not None
    assert loaded.options[2] == "c"
    assert loaded.passage is not None
    assert loaded.passage.title == "Votre nouvel appartement"
    assert loaded.active is True
