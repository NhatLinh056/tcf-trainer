"""Elo-style ratings expressed on the TCF score scale (100–699).

Both the learner (per section and per topic) and every question carry a rating.
A question's starting rating comes from its CEFR level.
"""

LEVEL_RATING: dict[str, float] = {
    "A1": 150, "A2": 250, "B1": 350, "B2": 450, "C1": 550, "C2": 650,
}

MIN_RATING = 100.0
MAX_RATING = 699.0
START_RATING = 250.0  # A2: where the learner starts before placement
SCALE = 200.0  # a 100-point gap means a ~76 % chance of answering correctly

# Checked against France Éducation international's "Grilles de niveaux du TCF":
# A1 101–199, A2 200–299, B1 300–399, B2 400–499, C1 500–599, C2 600–699.
_BANDS = ((200, "A1"), (300, "A2"), (400, "B1"), (500, "B2"), (600, "C1"))


def _clamp(value: float) -> float:
    return max(MIN_RATING, min(MAX_RATING, value))


def expected(user: float, item: float) -> float:
    """Probability that a learner rated ``user`` answers an item rated ``item`` correctly."""
    return 1 / (1 + 10 ** ((item - user) / SCALE))


def update(
    user: float, item: float, correct: bool, k_user: float = 24, k_item: float = 8
) -> tuple[float, float]:
    """Return the new (user, item) ratings after one answer."""
    surprise = (1.0 if correct else 0.0) - expected(user, item)
    return _clamp(user + k_user * surprise), _clamp(item - k_item * surprise)


def level_threshold(level: str) -> int:
    """Minimum displayed score for a target level."""
    return int(LEVEL_RATING[level] - 50)


def level_for(rating: float) -> str:
    """CEFR level matching a rating on the TCF scale."""
    for upper, level in _BANDS:
        if rating < upper:
            return level
    return "C2"
