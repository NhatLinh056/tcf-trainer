"""Imports every feature's models so that ``Base.metadata`` knows all tables."""

from tcf.content.models import (
    Dictation,
    GrammarNote,
    Passage,
    Question,
    QuestionFlag,
    Unit,
    VocabEntry,
)
from tcf.dictation.models import DictationAttempt
from tcf.exam.models import ExamRelease
from tcf.planner.models import StudyDay
from tcf.practice.models import Attempt, SkillRating
from tcf.profile.models import Profile
from tcf.vocab.models import VocabCard, VocabReview

__all__ = [
    "Attempt", "Dictation", "DictationAttempt", "ExamRelease", "GrammarNote", "Passage",
    "Profile", "Question", "QuestionFlag", "SkillRating", "StudyDay", "Unit", "VocabCard",
    "VocabEntry", "VocabReview",
]
