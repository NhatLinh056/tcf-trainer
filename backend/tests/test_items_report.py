"""Item statistics that point at questions whose key or distractors look wrong."""

from datetime import date

from sqlalchemy.orm import Session
from typer.testing import CliRunner

from tcf.content.models import Question
from tcf.exam.service import item_report
from tcf.practice.models import Attempt


def _question(session: Session, qid: str) -> None:
    session.add(Question(id=qid, section="structures", level="B1", topic="t", prompt="?",
                         options=["a", "b", "c", "d"], answer=0, explanation_vi="-",
                         difficulty=350, active=True))


def _answers(session: Session, qid: str, chosen: list[int]) -> None:
    for c in chosen:
        session.add(Attempt(question_id=qid, chosen=c, correct=c == 0, mode="practice",
                            day=date(2027, 1, 1)))


def test_items_report_flags_distractor(session: Session) -> None:
    for qid in ("q-ok", "q-trap", "q-easy", "q-new"):
        _question(session, qid)
    session.flush()
    _answers(session, "q-ok", [0, 0, 0, 1, 2])
    _answers(session, "q-trap", [2, 2, 2, 0, 1])
    _answers(session, "q-easy", [0, 0, 0, 0, 0])
    _answers(session, "q-new", [0])
    session.flush()
    stats = {s.question_id: s for s in item_report(session)}
    assert set(stats) == {"q-ok", "q-trap", "q-easy", "q-new"}
    trap = stats["q-trap"]
    assert (trap.attempts, trap.p_correct, trap.top_distractor, trap.top_distractor_share) == (
        5, 0.2, 2, 0.6)
    assert trap.flag == "distractor chosen more than the key"
    assert stats["q-easy"].flag == "always right after 5+ attempts"
    assert stats["q-ok"].flag is None and stats["q-new"].flag is None
    assert item_report(session)[0].question_id in ("q-trap", "q-easy")


def test_items_report_cli(session: Session, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from tcf import cli

    _question(session, "q-trap")
    session.flush()
    _answers(session, "q-trap", [2, 2, 1])
    session.flush()
    monkeypatch.setattr(cli, "_session", lambda: session)
    result = CliRunner().invoke(cli.app, ["items", "report"])
    assert result.exit_code == 0, result.output
    assert "q-trap" in result.output and "distractor" in result.output
