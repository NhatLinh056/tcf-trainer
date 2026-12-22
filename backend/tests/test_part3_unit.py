"""Non-DB unit tests for Part 3: conjugation, dynamic daily shares, Elo history, readiness."""

from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from tcf.config import Settings
from tcf.main import create_app
from tcf.planner.service import SHARES, dynamic_shares, plan_counts
from tcf.practice.conjugation import TENSES, VERBS, _conjugate, generate_drills
from tcf.practice.router import SectionProgress, build_elo_history, compute_readiness


def test_conjugation_table_complete_and_accurate() -> None:
    assert len(VERBS) == 33
    by_inf = {v.infinitive: v for v in VERBS}
    for v in VERBS:
        for tense in TENSES:
            indices = (1, 3, 4) if tense == "imperatif" else range(6)
            for idx in indices:
                ans, accepted = _conjugate(v, tense, idx)
                assert ans and ans in accepted

    assert _conjugate(by_inf["être"], "subjonctif", 2)[0] == "soit"
    assert _conjugate(by_inf["être"], "imperatif", 1)[0] == "sois"
    assert _conjugate(by_inf["avoir"], "imperatif", 4)[0] == "ayez"
    assert _conjugate(by_inf["savoir"], "imperatif", 3)[0] == "sachons"
    assert _conjugate(by_inf["aller"], "imperatif", 1)[0] == "va"
    assert _conjugate(by_inf["faire"], "subjonctif", 0)[0] == "fasse"
    assert _conjugate(by_inf["savoir"], "subjonctif", 3)[0] == "sachions"
    assert _conjugate(by_inf["aller"], "futur", 0)[0] == "irai"
    assert _conjugate(by_inf["devoir"], "passe_compose", 0)[0] == "ai dû"
    assert _conjugate(by_inf["recevoir"], "present", 2)[0] == "reçoit"
    _, aller_pc = _conjugate(by_inf["aller"], "passe_compose", 0)
    assert "suis allé" in aller_pc and "suis allée" in aller_pc

    # Reflexive verbs & plus-que-parfait / imperative
    assert _conjugate(by_inf["se lever"], "present", 0)[0] == "me lève"
    assert _conjugate(by_inf["se lever"], "imperatif", 1)[0] == "lève-toi"
    assert "m'étais levée" in _conjugate(by_inf["se lever"], "plus_que_parfait", 0)[1]
    assert _conjugate(by_inf["s'inscrire"], "present", 0)[0] == "m'inscris"
    assert "t'es inscrite" in _conjugate(by_inf["s'inscrire"], "passe_compose", 1)[1]
    assert _conjugate(by_inf["se souvenir"], "imperatif", 4)[0] == "souvenez-vous"
    assert all(d.verb not in ("pouvoir", "devoir")
               for d in generate_drills(tense="imperatif", count=100, seed=1))

    drills = generate_drills(level="A2", tense="subjonctif", count=6, seed=42)
    assert len(drills) == 6
    assert all(d.level == "A2" and d.tense == "subjonctif" for d in drills)


def test_conjugation_endpoint(tmp_path: Path) -> None:
    (tmp_path / "lexicon.tsv").write_text(
        "form\tlemma\tlevel\tfreq\tipa\tpos\tgender\tverb_info\n"
        "soit\têtre\tA1\t100\tswa\tVER\t\tsub:pre:3\n",
        encoding="utf-8",
    )
    app = create_app(Settings(data_dir=tmp_path))
    with TestClient(app) as client:
        res = client.get("/api/practice/conjugation",
                         params={"level": "A2", "tense": "subjonctif", "count": 5})
        assert res.status_code == 200
        rows = res.json()
        assert len(rows) == 5
        assert all(r["level"] == "A2" and r["tense"] == "subjonctif" for r in rows)


def test_dynamic_shares_preserves_default_and_adapts() -> None:
    equal = {"listening": 250.0, "structures": 250.0, "reading": 250.0}
    assert dynamic_shares(equal, "B1", None) == SHARES
    assert dynamic_shares(equal, "B1", 60) == SHARES
    assert plan_counts(60, due=0, shares=dynamic_shares(equal, "B1", 60)) == plan_counts(60, due=0)

    weak_listening = {"listening": 220.0, "structures": 340.0, "reading": 300.0}
    shifted = dynamic_shares(weak_listening, "B1", 60)
    assert abs(sum(shifted.values()) - 1.0) < 1e-9
    assert shifted["listening"] > SHARES["listening"]
    assert shifted["structures"] < SHARES["structures"]

    sprint = dynamic_shares(equal, "B1", 20)
    assert abs(sum(sprint.values()) - 1.0) < 1e-9
    assert sprint["listening"] > SHARES["listening"]
    assert sprint["reading"] > SHARES["reading"]
    assert sprint["vocab"] < SHARES["vocab"]


def test_elo_history_and_readiness() -> None:
    start = date(2027, 1, 1)
    mid = date(2027, 1, 15)
    attempts = [
        (start, "listening", 250.0, True),
        (mid, "listening", 260.0, True),
        (mid, "structures", 250.0, False),
    ]
    history = build_elo_history(
        attempts,
        {"listening": 290.0, "structures": 240.0, "reading": 250.0},
        start,
        mid,
    )
    end_li = [p for p in history if p.section == "listening"][-1]
    assert end_li.rating == 290.0

    sections_ready = [
        SectionProgress(section="listening", rating=320, level="B1", correct_28d=8, total_28d=10),
        SectionProgress(section="structures", rating=310, level="B1", correct_28d=7, total_28d=10),
        SectionProgress(section="reading", rating=305, level="B1", correct_28d=7, total_28d=10),
    ]
    assert compute_readiness(sections_ready, history, 300, 30).status == "ready"

    sections_gap = [
        SectionProgress(section="listening", rating=290, level="A2", correct_28d=8, total_28d=10),
        SectionProgress(section="structures", rating=310, level="B1", correct_28d=7, total_28d=10),
        SectionProgress(section="reading", rating=320, level="B1", correct_28d=7, total_28d=10),
    ]
    readiness = compute_readiness(sections_gap, history, 300, 90)
    assert readiness.status == "on_track"
    assert readiness.weakest_section == "listening"
    assert readiness.gap == 10
    assert readiness.velocity_per_week is not None and readiness.velocity_per_week > 0

    sections_empty = [
        SectionProgress(section=s, rating=250, level="A2", correct_28d=0, total_28d=0)
        for s in ("listening", "structures", "reading")
    ]
    assert compute_readiness(sections_empty, [], 300, 30).status == "no_data"
