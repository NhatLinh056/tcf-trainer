"""Lexicon building and CEFR level estimation of a text."""

import io
import zipfile
from pathlib import Path

import pytest
from openpyxl import Workbook

from tcf.content.importer import load_packs
from tcf.sources.lexicon import Lexicon, build_lexicon
from tcf.sources.tagger import calibrate, text_level
from tests.test_schemas_v2 import _dictation, _pack

LEX = Path(__file__).parent / "fixtures" / "lexicon.tsv"


@pytest.fixture(scope="module")
def lex() -> Lexicon:
    return Lexicon.load(LEX)


def test_level_by_coverage(lex: Lexicon) -> None:
    easy = "Le chat mange dans la maison. Il va au train demain."
    assert text_level(easy, lex).level == "A1"
    # 1 B2 word among 20 known words: 95 % at A1 is reached at coverage 0.95.
    one_hard = ("Le chat mange dans la maison avec une revendication et il va au train "
                "pour le grand jour de demain")
    assert text_level(one_hard, lex, coverage=0.95).level == "A1"
    assert text_level(one_hard, lex, coverage=0.99).level == "B2"


def test_elision_and_case(lex: Lexicon) -> None:
    result = text_level("L'avait-il ? Qu'il parte !", lex)
    assert "l" not in result.unknown and "avait" not in result.unknown


def test_numbers_names_and_unknown_ignored(lex: Lexicon) -> None:
    result = text_level("Le train de Marseille part à 12 h 30 avec Zorglub.", lex)
    assert result.level == "A1"
    assert "marseille" not in result.unknown and "12" not in result.unknown
    assert result.unknown == ["h"]


def test_grammar_flags_bump_level(lex: Lexicon) -> None:
    text = ("La maison fut construite par le petit. La salle dans laquelle il avait mangé "
            "est grande.")
    result = text_level(text, lex)
    assert {"passif", "relatif composé", "plus-que-parfait"} <= set(result.grammar_flags)
    assert result.level == "B2"  # B1 from 'laquelle', +1 for the flags


def test_calibrate_counts_exact_and_adjacent(tmp_path: Path, lex: Lexicon) -> None:
    sentences = ["Le chat mange dans la maison.", "Il va au train demain."]
    _pack(tmp_path, "dictation", [
        _dictation(id="di-a1-0001", level="A1", sentences=sentences),
        _dictation(id="di-a2-0001", level="A2", sentences=sentences),
        _dictation(id="di-b2-0001", level="B2", sentences=sentences),
    ])
    result = calibrate(load_packs(tmp_path), lex)
    assert (result.n, result.exact, result.adjacent) == (3, 1, 2)


def test_hyphen_parts_and_number_words(lex: Lexicon) -> None:
    result = text_level("Est-ce que le train part à dix-huit heures trente ?", lex)
    assert "est-ce" not in result.unknown
    assert "dix-huit" not in result.unknown and "trente" not in result.unknown
    assert result.level == "A1"


def _lexique_zip(tmp_path: Path, rows: list[list[object]]) -> Path:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.append(["1_Mot", "2_Phono", "3_Phono_IPA", "4_Lemme", "5_Cgram", "6_CgramOrtho",
               "7_Genre", "8_Nombre", "9_InfoVER", "10_FreqMot", "11_FreqOrtho",
               "12_FreqLemme"])
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    path = tmp_path / "Lexique.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("Lexique 415/Lexique4.15.xlsx", buf.getvalue())
    return path


def test_build_lexicon_from_lexique_and_flelex(tmp_path: Path) -> None:
    lexique = _lexique_zip(tmp_path, [
        ["mangeons", "", "mɑ̃ʒɔ̃", "manger", "VER", "", "", "", "ind:pre:1,imp:pre:1",
         5.0, 5.0, 80.0],
        ["revendications", "", "ʁəvɑ̃dikasjɔ̃", "revendication", "NOM", "", "f", "p", "",
         0.5, 0.5, 1.5],
        ["congé", "", "kɔ̃ʒe", "congé", "NOM", "", "m", "s", "", 10.0, 10.0, 20.0],
        ["inscrire", "", "ɛ̃skʁiʁ", "inscrire", "VER", "", "", "", "inf", 8.0, 8.0, 30.0],
        ["zigouiller", "", "", "zigouiller", "VER", "", "", "", "", 0.2, 0.2, 0.2],
        ["ma", "", "ma", "mon", "ADJ:pos", "", "f", "s", "", 900.0, 900.0, 2000.0],
    ])
    flelex = tmp_path / "FleLex_CRF.csv"
    flelex.write_text(
        "word\ttag\tfreq_a1\tfreq_a2\tfreq_b1\tfreq_b2\tfreq_c1\tfreq_c2\tfreq_total\t\n"
        "manger\tV\t40.0\t30.0\t10.0\t5.0\t1.0\t0.0\t20.0\t\n"
        "revendication\tN\t0.0\t0.2\t0.0\t4.0\t3.0\t1.0\t1.0\t\n"
        "mon\tDET\t0.0\t0.0\t0.0\t0.0\t9.0\t0.0\t1.0\t\n", encoding="utf-8")
    out = tmp_path / "lexicon.tsv"
    # 6 Lexique forms + 3 FLELex lemmas
    assert build_lexicon(lexique, flelex, out, min_freq=1.0) == 9
    lex = Lexicon.load(out)
    assert lex.level_of("mangeons") == "A1"           # first FLELex level with freq >= 1
    assert lex.level_of("revendications") == "B2"     # 0.2 at A2 is below the threshold
    assert lex.level_of("zigouiller") == "C2"         # not in FLELex: from frequency
    assert lex.level_of("ma") == "A1"                 # very frequent in Lexique wins
    assert lex.level_of("manger") == "A1"             # FLELex lemma added as a form
    assert lex.lemma_of("mangeons") == "manger"
    assert lex.ipa_of("mangeons") == "mɑ̃ʒɔ̃"
    assert lex.ipa_of("le congé") == "kɔ̃ʒe"
    assert lex.ipa_of("s'inscrire") == "sɛ̃skʁiʁ"
    assert lex.ipa_of("motinconnu") is None
    info = lex.info_of("mangeons")
    assert info is not None and info.verb_info == "ind:pre:1,imp:pre:1"


def test_load_optional_lexicon_and_legacy_columns(tmp_path: Path) -> None:
    from tcf.sources.lexicon import load_optional_lexicon

    legacy = Lexicon.load(LEX)
    assert legacy.lemma_of("fut") == "être"
    assert legacy.ipa_of("bonjour") is None

    missing = tmp_path / "nope.tsv"
    assert load_optional_lexicon(missing) is None

    tsv = tmp_path / "lexicon.tsv"
    tsv.write_text("form\tlemma\tlevel\tfreq\tipa\tpos\tgender\tverb_info\n"
                   "bonjour\tbonjour\tA1\t100\tbɔ̃ʒuʁ\tNOM\tm\t\n", encoding="utf-8")
    first = load_optional_lexicon(tsv)
    assert first is not None and first.ipa_of("bonjour") == "bɔ̃ʒuʁ"
    assert load_optional_lexicon(tsv) is first

    tsv.write_text("form\tlemma\tlevel\tfreq\tipa\tpos\tgender\tverb_info\n"
                   "bonjour\tbonjour\tA1\t100\tbɔ̃ʒuʁ\tNOM\tm\t\n"
                   "salut\tsalut\tA1\t80\tsaly\tNOM\tm\t\n", encoding="utf-8")
    refreshed = load_optional_lexicon(tsv)
    assert refreshed is not None and refreshed.ipa_of("salut") == "saly"
