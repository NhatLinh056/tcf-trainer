"""Imports every feature's models so that ``Base.metadata`` knows all tables."""

from tcf.content.models import (
    Dictation,
    GrammarNote,
    GrammarNoteBookmark,
    Passage,
    Question,
    QuestionBookmark,
    QuestionFlag,
    Unit,
    VocabEntry,
)
from tcf.dictation.models import DictationAttempt
from tcf.exam.models import ExamRelease, ExamSession
from tcf.path.models import CheckpointSession, ExternalListening, LessonView, UnitProgress
from tcf.planner.models import StudyDay
from tcf.practice.models import Attempt, SkillRating
from tcf.profile.models import Profile
from tcf.vocab.models import VocabCard, VocabReview

__all__ = [
    "Attempt", "CheckpointSession", "Dictation", "DictationAttempt", "ExamRelease", "ExamSession",
    "ExternalListening",
    "GrammarNote", "GrammarNoteBookmark", "LessonView", "Passage", "Profile", "Question",
    "QuestionBookmark", "QuestionFlag",
    "SkillRating", "StudyDay", "Unit", "UnitProgress", "VocabCard", "VocabEntry",
    "VocabReview",
]
