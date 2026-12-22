"""Non-DB unit tests for Batch 1: vocab Anki/CSV export and PersonalWord backup schema."""

from datetime import UTC, datetime

from tcf.backup.router import Backup, PersonalWord
from tcf.content.models import VocabEntry
from tcf.vocab.router import format_vocab_export


def test_format_vocab_export_tsv_and_csv() -> None:
    entries = [
        (
            VocabEntry(
                id="vo-1", fr="le congé", vi="kỳ nghỉ phép", pos="noun", gender="m",
                level="B1", theme="travail", example_fr="Je prends\nun congé.",
                example_vi="Tôi nghỉ phép.", source="content", active=True,
            ),
            "kɔ̃ʒe",
        ),
        (
            VocabEntry(
                id="pv-1", fr="la flânerie", vi="sự dạo chơi", pos="noun", gender="f",
                level="B2", theme="loisirs urbains", example_fr=None,
                example_vi=None, source="personal", active=True,
            ),
            None,
        ),
    ]
    tsv = format_vocab_export(entries, "tsv")
    lines = tsv.strip().split("\n")
    assert lines[0] == "le congé /kɔ̃ʒe/\tkỳ nghỉ phép — Je prends un congé.\ttcf B1 travail"
    assert lines[1] == "la flânerie\tsự dạo chơi\ttcf B2 loisirs_urbains"

    csv_text = format_vocab_export(entries, "csv")
    assert csv_text.startswith("\ufefffr,ipa,vi,pos,gender,level,theme,example_fr,example_vi\n")
    assert "le congé,kɔ̃ʒe,kỳ nghỉ phép,noun,m,B1,travail" in csv_text


def test_personal_word_backup_preserves_pos_and_gender_with_defaults() -> None:
    legacy = PersonalWord(id="pv-1", fr="le mot", vi="từ", level="A2", example_fr=None)
    assert (legacy.pos, legacy.gender) == ("other", None)

    modern = PersonalWord(
        id="pv-2", fr="la maison", vi="nhà", level="A2", example_fr=None, pos="noun", gender="f"
    )
    backup = Backup(
        version=1,
        exported_at=datetime.now(UTC),
        profile={  # type: ignore[arg-type]
            "target_level": "B1", "exam_date": None, "daily_minutes": 45,
            "ignore_punct": True, "ignore_accents": False, "placement_done": True,
        },
        skill_ratings=[],
        attempts=[],
        vocab_cards=[],
        vocab_reviews=[],
        personal_vocab=[legacy, modern],
        dictation_attempts=[],
        study_days=[],
    )
    assert backup.personal_vocab[1].pos == "noun"
    assert backup.personal_vocab[1].gender == "f"
