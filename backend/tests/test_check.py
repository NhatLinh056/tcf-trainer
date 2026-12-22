"""``tcf check``: content rules beyond the schema."""

from pathlib import Path
from typing import Any

from tcf.content.check import check_packs
from tcf.content.importer import load_packs
from tests.test_schemas_v2 import SOURCE_SA, _pack, _reading


def _listening(i: int, **extra: Any) -> dict[str, Any]:
    return {"id": f"li-b1-{9000 + i}", "level": "B1", "topic": "t", "format": "dialogue",
            "script": [{"voice": "f1", "text": f"Le train numéro {i} part à midi."}],
            "prompt": "Quand ?", "options": ["À midi", "Le soir", "Demain", "Jamais"],
            "answer": 0, "explanation_vi": "midi", **extra}


def _report(tmp_path: Path) -> tuple[str, str]:
    report = check_packs(load_packs(tmp_path))
    return "\n".join(report.errors), "\n".join(report.warnings)


def test_evidence_required_for_sourced_or_exam_items(tmp_path: Path) -> None:
    item = _reading(source=SOURCE_SA)
    del item["questions"][0]["evidence"]
    _pack(tmp_path, "reading", [item])
    _pack(tmp_path, "listening", [_listening(1, split="exam", exam_form="A"),
                                  _listening(2)])
    errors, _ = _report(tmp_path)
    assert "re-b1-9001-q1: evidence is required" in errors
    assert "li-b1-9001: evidence is required" in errors
    assert "li-b1-9002" not in errors


def test_evidence_must_occur_in_text(tmp_path: Path) -> None:
    good = _reading(source=SOURCE_SA)
    good["questions"][0]["evidence"] = "fermée  lundi"  # extra space still matches
    bad = _reading(id="re-b1-9002", source=SOURCE_SA, text="Ouvert tous les jours.")
    bad["questions"][0]["id"] = "re-b1-9002-q1"
    _pack(tmp_path, "reading", [good, bad])
    _pack(tmp_path, "listening", [_listening(3, evidence="part à midi")])
    errors, _ = _report(tmp_path)
    assert "re-b1-9001-q1" not in errors
    assert "re-b1-9002-q1: evidence not found" in errors
    assert "li-b1-9003" not in errors


def test_same_text_used_twice(tmp_path: Path) -> None:
    twin = _reading(id="re-b1-9002", text="La salle  sera fermée lundi.")
    twin["questions"][0]["id"] = "re-b1-9002-q1"
    _pack(tmp_path, "reading", [_reading(), twin])
    errors, _ = _report(tmp_path)
    assert "re-b1-9002: same text as re-b1-9001" in errors


def test_exam_text_equal_to_practice_text(tmp_path: Path) -> None:
    exam = _reading(id="re-b1-9002", split="exam", exam_form="A")
    exam["questions"][0]["id"] = "re-b1-9002-q1"
    _pack(tmp_path, "reading", [_reading(), exam])
    errors, _ = _report(tmp_path)
    assert "re-b1-9002: exam item reuses the text of practice item re-b1-9001" in errors


def test_exam_grammar_cannot_reuse_practice_prompt(tmp_path: Path) -> None:
    item = {"id": "ex-a-st-01", "level": "A2", "topic": "test", "prompt": "Il ___ ici.",
            "options": ["est", "es", "sont", "êtes"], "answer": 0, "explanation_vi": "abc"}
    _pack(tmp_path, "structures", [{**item, "split": "exam", "exam_form": "A"},
                                   {**item, "id": "st-a2-1234", "prompt": "IL  ___ ici."}])
    errors, _ = _report(tmp_path)
    assert "st-a2-1234" in errors and "ex-a-st-01" in errors


def test_practice_grammar_cannot_reuse_practice_prompt(tmp_path: Path) -> None:
    item = {"id": "st-a2-0001", "level": "A2", "topic": "test", "prompt": "Il ___ ici.",
            "options": ["est", "es", "sont", "êtes"], "answer": 0, "explanation_vi": "abc"}
    _pack(tmp_path, "structures", [item, {**item, "id": "st-a2-0002", "prompt": "il  ___ ici."}])
    errors, _ = _report(tmp_path)
    assert "st-a2-0002: same grammar prompt as st-a2-0001" in errors


def test_longest_option_bias_warning(tmp_path: Path) -> None:
    biased = [_listening(i, options=["À midi exactement, comme prévu", "Le soir", "Demain",
                                     "Jamais"]) for i in range(10)]
    _pack(tmp_path, "listening", biased)
    _, warnings = _report(tmp_path)
    assert "listening/p.yaml: correct option is the longest in 10/10 questions" in warnings


def test_balanced_pack_has_no_warning(tmp_path: Path) -> None:
    _pack(tmp_path, "listening", [_listening(i) for i in range(10)])
    errors, warnings = _report(tmp_path)
    assert errors == "" and warnings == ""
