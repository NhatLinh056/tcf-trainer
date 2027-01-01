from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tcf.content.models import Dictation, Unit, VocabEntry
from tcf.planner.models import StudyDay
from tcf.planner.service import plan_counts
from tcf.vocab import srs
from tcf.vocab.models import VocabCard
from tests.helpers import make_questions

DAY = "2027-01-10"


def _tasks(client: TestClient, day: str = DAY) -> dict[str, dict]:
    body = client.get("/api/today", params={"day": day}).json()
    return {t["kind"]: t for t in body["tasks"]}


def _seed_full_pool(session: Session) -> None:
    for section in ("listening", "structures", "reading"):
        for level in ("A2", "B1"):
            make_questions(session, section, level, 15)
    for i in range(6):
        session.add(Dictation(id=f"di-a2-gen-{i}", level="A2", topic="t", title="T", voice="f1",
                              sentences=["Un.", "Deux.", "Trois.", "Quatre."],
                              audio_keys=[None] * 4, active=True))
    for i in range(30):
        session.add(VocabEntry(id=f"vo-a2-gen-{i:03d}", fr=f"mot{i}", vi="từ", pos="noun",
                               level="A2", theme="t", source="content", active=True))
    session.flush()


def _due_cards(session: Session, n: int) -> None:
    past = datetime.now(UTC) - timedelta(hours=1)
    for i in range(n):
        entry_id = f"vo-a2-gen-{i:03d}"
        session.add(VocabCard(entry_id=entry_id, card=srs.new_card(past), due=past))
    session.flush()


def test_plan_counts_formula() -> None:
    assert plan_counts(60, due=0) == {
        "vocab_review": 0, "vocab_new": 16, "listening": 10, "dictation": 12,
        "structures": 12, "reading": 8,
    }
    counts = plan_counts(60, due=30)
    assert (counts["vocab_review"], counts["vocab_new"]) == (30, 6)
    assert plan_counts(60, due=500)["vocab_review"] == 48


def test_counts_for_60_minutes_no_due(client: TestClient, session: Session) -> None:
    _seed_full_pool(session)
    tasks = _tasks(client)
    assert tasks["listening"]["planned"] == 10
    assert tasks["structures"]["planned"] == 12
    assert tasks["dictation"]["planned"] >= 12
    assert tasks["reading"]["planned"] >= 8
    assert tasks["vocab_new"]["planned"] == 16
    assert tasks["vocab_review"]["planned"] == 0


def test_vocab_split_with_30_due(client: TestClient, session: Session) -> None:
    _seed_full_pool(session)
    _due_cards(session, 30)
    tasks = _tasks(client)
    assert tasks["vocab_review"]["planned"] == 30
    assert tasks["vocab_new"]["planned"] == 0  # all 30 entries already have cards


def test_plan_stable_within_day(client: TestClient, session: Session) -> None:
    _seed_full_pool(session)
    first = _tasks(client)
    second = _tasks(client)
    assert first["listening"]["item_ids"] == second["listening"]["item_ids"]
    assert session.get(StudyDay, date(2027, 1, 10)) is not None


def test_done_counts_by_client_day(client: TestClient, session: Session) -> None:
    """Review Focus 3: the client's local day decides, never the server clock."""
    _seed_full_pool(session)
    qid = _tasks(client)["structures"]["item_ids"][0]
    client.post("/api/attempts", json={"question_id": qid, "chosen": 0, "mode": "practice",
                                       "day": DAY})
    assert _tasks(client)["structures"]["done"] == 1
    assert _tasks(client, "2027-01-09")["structures"]["done"] == 0


def test_resume_after_lesson_quiz_skips_only_the_answered_question(
    client: TestClient, session: Session,
) -> None:
    make_questions(session, "structures", "A2", 12)
    ids = _tasks(client)["structures"]["item_ids"]

    def answer(qid: str) -> None:
        response = client.post("/api/attempts", json={
            "question_id": qid, "chosen": 0, "mode": "practice", "day": DAY,
        })
        assert response.status_code == 200

    answer(ids[4])
    task = _tasks(client)["structures"]
    assert task["remaining_ids"] == ids[:4] + ids[5:]
    for qid in task["remaining_ids"]:
        answer(qid)
    complete = _tasks(client)["structures"]
    assert complete["item_ids"] == ids
    assert complete["done"] == complete["planned"] == 12
    assert complete["remaining_ids"] == []


def test_dictation_done_counts_sentences(client: TestClient, session: Session) -> None:
    _seed_full_pool(session)
    did = _tasks(client)["dictation"]["item_ids"][0]
    # An unfinished wrong guess must not count as completed.
    client.post(f"/api/dictations/{did}/sentences/0/check", json={"typed": "wrong", "day": DAY})
    assert _tasks(client)["dictation"]["done"] == 0
    # Finalizing (perfect or revealed) counts as done.
    client.post(f"/api/dictations/{did}/sentences/0/check", json={"typed": "Un.", "day": DAY})
    client.post(f"/api/dictations/{did}/sentences/1/check",
                json={"typed": "x", "day": DAY, "reveal": True})
    task = _tasks(client)["dictation"]
    assert task["done"] == 2
    assert did in task["remaining_ids"]


def test_empty_pool_returns_zero_planned(client: TestClient) -> None:
    """Review Focus 4: no content at all is not an error."""
    body = client.get("/api/today", params={"day": DAY}).json()
    assert all(t["planned"] == 0 for t in body["tasks"])
    assert body["streak"] == 0


def test_window_widens_when_short(client: TestClient, session: Session) -> None:
    """Review Focus 4: too few items near the learner's level → take harder/easier ones."""
    make_questions(session, "listening", "A2", 3)
    make_questions(session, "listening", "B2", 10)
    ids = _tasks(client)["listening"]["item_ids"]
    assert len(ids) == 10
    assert sum("-b2-" in i for i in ids) == 7


def test_prefers_unseen_over_answered(client: TestClient, session: Session) -> None:
    ids = make_questions(session, "structures", "A2", 14)
    for qid in ids[:4]:
        client.post("/api/attempts", json={"question_id": qid, "chosen": 0, "mode": "practice",
                                           "day": "2027-01-01"})
    planned = _tasks(client)["structures"]["item_ids"]
    # Dynamic shares adapt task length once ratings diverge; every planned item must be unseen.
    assert len(planned) >= 8
    assert set(planned) <= set(ids[4:])


def test_days_left(client: TestClient) -> None:
    client.put("/api/profile", json={"target_level": "B1", "exam_date": "2027-06-01",
                                     "daily_minutes": 60, "ignore_punct": True,
                                     "ignore_accents": False})
    body = client.get("/api/today", params={"day": DAY}).json()
    assert body["days_left"] == (date(2027, 6, 1) - date(2027, 1, 10)).days


def test_streak_counts_back_from_yesterday(client: TestClient, session: Session) -> None:
    make_questions(session, "structures", "A2", 40)
    for day in ("2027-01-07", "2027-01-08", "2027-01-09"):
        for qid in _tasks(client, day)["structures"]["item_ids"]:
            client.post("/api/attempts", json={"question_id": qid, "chosen": 0,
                                               "mode": "practice", "day": day})
    body = client.get("/api/today", params={"day": DAY}).json()
    assert body["streak"] == 3


def test_practice_next_excludes_planned_items(client: TestClient, session: Session) -> None:
    _seed_full_pool(session)
    planned = set(_tasks(client)["structures"]["item_ids"])
    extra = client.get("/api/practice/next",
                       params={"section": "structures", "count": 5, "day": DAY}).json()
    assert len(extra["item_ids"]) == 5
    assert not planned & set(extra["item_ids"])


def test_learn_specific_entries(client: TestClient, session: Session) -> None:
    _seed_full_pool(session)
    wanted = _tasks(client)["vocab_new"]["item_ids"][:2]
    learned = client.post("/api/vocab/learn",
                          json={"count": 2, "day": DAY, "entry_ids": wanted}).json()
    assert [e["id"] for e in learned] == wanted


# --- Planner v2: learning path, weakness, retries ----------------------------------

def _path_unit(session: Session, theme: str = "t", level: str = "B1") -> Unit:
    from tcf.content.models import GrammarNote, Unit

    session.add(GrammarNote(id="gn-u", level=level, title="Le subjonctif", body_md="-",
                            active=True))
    session.flush()
    unit = Unit(id="unit-b1-01", level=level, order=1, title_vi="U", grammar_note_ids=["gn-u"],
                theme=theme, active=True)
    session.add(unit)
    session.flush()
    return unit


def _link_to_note(session: Session, ids: list[str]) -> None:
    from tcf.content.models import Question

    for qid in ids:
        question = session.get(Question, qid)
        assert question is not None
        question.grammar_note_id = "gn-u"
    session.flush()


def test_unit_share_seventy_percent(session: Session) -> None:
    from tcf.planner.service import select_items

    unit = _path_unit(session)
    in_unit = make_questions(session, "structures", "B1", 10)
    make_questions(session, "structures", "B1", 10, start=100)
    _link_to_note(session, in_unit)
    chosen = select_items(session, "structures", 10, date(2027, 1, 10), unit=unit)
    assert len(chosen) == 10
    assert sum(q in in_unit for q in chosen) >= 7
    few = select_items(session, "structures", 4, date(2027, 1, 10), unit=unit)
    assert sum(q in in_unit for q in few) >= 3


def test_thin_unit_pool_falls_back(session: Session) -> None:
    from tcf.planner.service import select_items

    unit = _path_unit(session)
    in_unit = make_questions(session, "structures", "B1", 2)
    make_questions(session, "structures", "B1", 12, start=100)
    _link_to_note(session, in_unit)
    chosen = select_items(session, "structures", 10, date(2027, 1, 10), unit=unit)
    assert len(chosen) == 10 and set(in_unit) <= set(chosen)


def test_weak_topic_ranked_first_within_tier(session: Session) -> None:
    from tcf.content.models import Question
    from tcf.planner.service import select_items
    from tcf.practice.models import Attempt, SkillRating

    session.add_all([SkillRating(section="structures", topic="", rating=350),
                     SkillRating(section="structures", topic="weak", rating=250),
                     SkillRating(section="structures", topic="strong", rating=350)])
    ids = make_questions(session, "structures", "B1", 16)
    for n, qid in enumerate(ids):
        question = session.get(Question, qid)
        assert question is not None
        question.topic = "weak" if n % 2 else "strong"
        if n < 10:  # five answered questions per topic: no exploration bonus
            session.add(Attempt(question_id=qid, chosen=0, correct=True, mode="practice",
                                day=date(2027, 1, 1)))
    session.flush()
    chosen = select_items(session, "structures", 3, date(2027, 1, 10))
    topics = {q.topic for q in session.query(Question).filter(Question.id.in_(chosen))}
    assert topics == {"weak"}


def test_retry_after_two_then_seven_days() -> None:
    from tcf.planner.service import retry_tier

    d = date(2027, 1, 10)
    once = [(False, d)]
    assert retry_tier(once, d + timedelta(days=1)) == 2
    assert retry_tier(once, d + timedelta(days=2)) == 1
    twice = [(False, d), (False, d + timedelta(days=2))]
    assert retry_tier(twice, d + timedelta(days=4)) == 2
    assert retry_tier(twice, d + timedelta(days=9)) == 1
    assert retry_tier([(False, d), (True, d + timedelta(days=3))], d + timedelta(days=30)) == 2
    assert retry_tier([], d) == 0


def test_lesson_task_on_first_unit_day(client: TestClient, session: Session) -> None:
    _path_unit(session)
    lesson = _tasks(client)["lesson"]
    assert (lesson["title_vi"], lesson["item_ids"], lesson["planned"], lesson["done"]) == (
        "Học bài: Le subjonctif", ["gn-u"], 1, 0)
    client.post("/api/lessons/gn-u/done", json={"day": DAY})
    assert _tasks(client)["lesson"]["done"] == 1
    assert "lesson" not in _tasks(client, "2027-01-11")


def test_resume_second_lesson(client: TestClient, session: Session) -> None:
    from tcf.content.models import GrammarNote

    unit = _path_unit(session)
    session.add(GrammarNote(id="gn-v", level="B1", title="Le passé", body_md="-", active=True))
    unit.grammar_note_ids = ["gn-u", "gn-v"]
    session.flush()
    assert _tasks(client)["lesson"]["item_ids"] == ["gn-u", "gn-v"]
    client.post("/api/lessons/gn-u/done", json={"day": DAY})
    assert _tasks(client)["lesson"]["remaining_ids"] == ["gn-v"]


def test_vocab_new_prefers_unit_theme(client: TestClient, session: Session) -> None:
    from tcf.vocab.router import pick_new_entries

    for i, (theme, level) in enumerate([("logement", "B1"), ("travail", "A2"),
                                        ("travail", "B1"), ("logement", "B1")]):
        session.add(VocabEntry(id=f"vo-{i}", fr=f"mot{i}", vi="từ", pos="noun", level=level,
                               theme=theme, source="content", active=True))
    session.flush()
    picked = pick_new_entries(session, 2, theme="travail", level="B1")
    assert [e.id for e in picked][0] == "vo-2"
    _path_unit(session, theme="travail")
    assert _tasks(client)["vocab_new"]["item_ids"][0] == "vo-2"


def test_learned_difficulty_for_passages_and_dictations(session: Session) -> None:
    from tcf.content.models import Question
    from tcf.dictation.models import DictationAttempt
    from tcf.planner.service import _picks

    ids = make_questions(session, "reading", "B1", 3)
    for qid, value in zip(ids, (300, 360, 420), strict=True):
        question = session.get(Question, qid)
        assert question is not None
        question.difficulty = value
    session.add(Dictation(id="di-b1-x", level="B1", topic="t", title="T", voice="f1",
                          sentences=["Un.", "Deux."], audio_keys=[None, None], active=True))
    session.flush()
    session.add_all([DictationAttempt(dictation_id="di-b1-x", sentence_index=i, typed="x",
                                      accuracy=0.5, day=date(2027, 1, 1)) for i in (0, 1)])
    session.flush()
    passage = next(p for p in _picks(session, "reading", date(2027, 1, 10)))
    assert passage.difficulty == 360
    dictation = next(p for p in _picks(session, "dictation", date(2027, 1, 10)))
    assert dictation.difficulty == 350 + 100 * (0.9 - 0.5)


def test_select_items_prefers_unit_theme_before_same_level_fallback(session: Session) -> None:
    from tcf.content.models import Question
    from tcf.planner.service import select_items

    unit = _path_unit(session, theme="travail", level="B1")
    ids = make_questions(session, "listening", "B1", 6)
    for n, qid in enumerate(ids):
        q = session.get(Question, qid)
        assert q is not None
        q.topic = "travail" if n < 2 else "logement"
    session.flush()
    chosen = select_items(session, "listening", 3, date(2027, 1, 10), unit=unit)
    assert set(ids[:2]) <= set(chosen)


def test_external_listening_counts_in_today_and_streak(client: TestClient) -> None:
    client.post("/api/external-listening", json={"day": "2027-01-09", "minutes": 15,
                                                 "source": "RFI"})
    client.post("/api/external-listening", json={"day": DAY, "minutes": 20, "source": "TV5Monde"})
    body = client.get("/api/today", params={"day": DAY}).json()
    assert body["external_listening_minutes"] == 20
    assert body["streak"] == 2


def test_regenerate_plan_keeps_completed_and_swaps_unfinished(
    client: TestClient, session: Session
) -> None:
    make_questions(session, "structures", "A2", 24)
    first = _tasks(client)["structures"]
    done_id = first["item_ids"][0]
    client.post("/api/attempts", json={"question_id": done_id, "chosen": 0, "mode": "practice",
                                       "day": DAY})
    regen = client.post("/api/today/regenerate", json={"day": DAY}).json()
    task = {t["kind"]: t for t in regen["tasks"]}["structures"]
    assert done_id in task["item_ids"]
    assert task["done"] == 1
    assert set(task["item_ids"]) != set(first["item_ids"])


def test_practice_formats_and_filter(client: TestClient, session: Session) -> None:
    from tcf.content.models import Question

    ids = make_questions(session, "listening", "A2", 6)
    for n, qid in enumerate(ids):
        q = session.get(Question, qid)
        assert q is not None
        q.format = "dialogue" if n < 4 else "news"
    session.flush()
    formats = client.get("/api/practice/formats", params={"section": "listening"}).json()
    assert formats == [{"format": "dialogue", "count": 4}, {"format": "news", "count": 2}]
    filtered = client.get("/api/practice/next", params={
        "section": "listening", "day": DAY, "count": 5, "format": "news",
    }).json()["item_ids"]
    assert set(filtered) == set(ids[4:])


# --- Changing the minutes a day ---------------------------------------------------------

def _set_minutes(client: TestClient, minutes: int, day: str | None = DAY) -> None:
    response = client.put("/api/profile", params={"day": day} if day else {}, json={
        "target_level": "B1", "exam_date": None, "daily_minutes": minutes,
        "ignore_punct": True, "ignore_accents": False})
    assert response.status_code == 200, response.text


def _answer(client: TestClient, ids: list[str]) -> None:
    for qid in ids:
        client.post("/api/attempts", json={"question_id": qid, "chosen": 0, "mode": "practice",
                                           "day": DAY})


def test_fewer_minutes_shorten_todays_plan(client: TestClient, session: Session) -> None:
    _seed_full_pool(session)
    before = _tasks(client)
    _set_minutes(client, 30)
    after = _tasks(client)
    for kind in ("listening", "structures", "reading", "dictation", "vocab_new"):
        assert after[kind]["planned"] < before[kind]["planned"], kind
        assert after[kind]["item_ids"] == before[kind]["item_ids"][:len(after[kind]["item_ids"])]


def test_more_minutes_extend_todays_plan(client: TestClient, session: Session) -> None:
    _seed_full_pool(session)
    _set_minutes(client, 30)
    before = _tasks(client)
    _set_minutes(client, 75)
    after = _tasks(client)
    for kind in ("listening", "structures", "reading", "dictation", "vocab_new"):
        ids = after[kind]["item_ids"]
        assert after[kind]["planned"] > before[kind]["planned"], kind
        assert ids[:len(before[kind]["item_ids"])] == before[kind]["item_ids"]
        assert len(ids) == len(set(ids))


def test_fewer_minutes_keep_finished_work(client: TestClient, session: Session) -> None:
    _seed_full_pool(session)
    before = _tasks(client)
    done = before["structures"]["item_ids"][-8:]
    _answer(client, done)
    words = before["vocab_new"]["item_ids"][-10:]
    client.post("/api/vocab/learn", json={"count": 10, "day": DAY, "entry_ids": words})
    for entry_id in words:
        client.post("/api/vocab/review", json={"entry_id": entry_id, "rating": 3, "day": DAY})
    learned = _tasks(client)["vocab_new"]["done"]
    _set_minutes(client, 15)
    after = _tasks(client)
    assert after["structures"]["item_ids"] == done
    assert after["structures"]["done"] == after["structures"]["planned"] == 8
    assert after["vocab_new"]["done"] == learned


def test_saving_other_settings_leaves_the_plan_alone(
        client: TestClient, session: Session) -> None:
    _seed_full_pool(session)
    _set_minutes(client, 60)
    before = _tasks(client)
    _answer(client, before["listening"]["item_ids"][:3])  # moves the shares between skills
    _set_minutes(client, 60)
    after = _tasks(client)
    assert {k: t["item_ids"] for k, t in after.items()} == {
        k: t["item_ids"] for k, t in before.items()}


def test_new_minutes_without_a_plan_yet(client: TestClient, session: Session) -> None:
    _seed_full_pool(session)
    _set_minutes(client, 30)
    assert session.get(StudyDay, date(2027, 1, 10)) is None
    assert _tasks(client)["listening"]["planned"] == 5


def test_long_days_use_all_their_minutes() -> None:
    """New words stop at 20 a day; the minutes left go to the other skills."""
    counts = plan_counts(240, due=0)
    assert counts["vocab_new"] == 20
    minutes = (20 * 0.75 + counts["listening"] * 1.5 + counts["dictation"]
               + counts["structures"] * 0.75 + counts["reading"] * 1.5)
    assert 234 <= minutes <= 240


# --- A plan that fits each skill, with new items first ----------------------------------

def _right_answers(session: Session, ids: list[str], day: date) -> None:
    from tcf.practice.models import Attempt

    session.add_all([Attempt(question_id=qid, chosen=0, correct=True, mode="practice", day=day)
                     for qid in ids])
    session.flush()


def test_each_skill_is_practised_at_its_own_level(client: TestClient, session: Session) -> None:
    """The unit follows the weakest skill; a strong reader still gets texts at their level."""
    from tcf.practice.models import SkillRating
    from tcf.profile.service import get_profile

    _path_unit(session, level="A2")
    get_profile(session).target_level = "B2"
    for section, rating in (("listening", 250), ("structures", 250), ("reading", 450)):
        session.add(SkillRating(section=section, topic="", rating=rating))
    for section in ("listening", "reading"):
        for level in ("A2", "B2"):
            make_questions(session, section, level, 30)
    tasks = _tasks(client)
    assert all("-b2-" in qid for qid in tasks["reading"]["item_ids"])
    assert all("-a2-" in qid for qid in tasks["listening"]["item_ids"])


def test_beginner_practises_at_a1(session: Session) -> None:
    from tcf.planner.service import select_items
    from tcf.practice.models import SkillRating

    unit = _path_unit(session, level="A1")
    session.add(SkillRating(section="listening", topic="", rating=150))
    easy = make_questions(session, "listening", "A1", 10)
    make_questions(session, "listening", "A2", 20)
    chosen = select_items(session, "listening", 10, date(2027, 1, 10), unit=unit)
    assert len(set(chosen) & set(easy)) >= 7


def test_new_items_come_before_items_already_right(session: Session) -> None:
    from tcf.planner.service import select_items

    unit = _path_unit(session, level="A2")
    known = make_questions(session, "listening", "A2", 10)
    fresh = make_questions(session, "listening", "B1", 20)
    _right_answers(session, known, date(2027, 1, 9))
    chosen = select_items(session, "listening", 10, date(2027, 1, 10), unit=unit)
    assert len(chosen) == 10 and set(chosen) <= set(fresh)


def test_old_right_answers_come_before_items_far_too_hard(session: Session) -> None:
    from tcf.planner.service import select_items

    known = make_questions(session, "listening", "A2", 12)
    make_questions(session, "listening", "C1", 20)
    _right_answers(session, known[:6], date(2027, 1, 2))
    _right_answers(session, known[6:], date(2027, 1, 1))
    chosen = select_items(session, "listening", 6, date(2027, 1, 10))
    assert set(chosen) == set(known[6:])  # the ones not seen for longest


def test_failed_dictation_waits_before_coming_back(session: Session) -> None:
    from tcf.dictation.models import DictationAttempt
    from tcf.planner.service import _picks

    _seed_full_pool(session)
    session.add(DictationAttempt(dictation_id="di-a2-gen-0", sentence_index=0, typed="x",
                                 accuracy=0.3, day=date(2027, 1, 9), final=True))
    session.flush()

    def tier(day: date) -> int:
        return next(p.tier for p in _picks(session, "dictation", day) if p.id == "di-a2-gen-0")

    assert [tier(date(2027, 1, d)) for d in (10, 11)] == [2, 1]
