from tcf.rating import START_RATING, expected, level_for, update


def test_expected_equal_is_half() -> None:
    assert expected(350, 350) == 0.5


def test_expected_100_above() -> None:
    assert round(expected(450, 350), 4) == 0.7597


def test_update_correct_even() -> None:
    assert update(350, 350, True) == (362.0, 346.0)


def test_update_wrong_even() -> None:
    assert update(350, 350, False) == (338.0, 354.0)


def test_update_clamps() -> None:
    assert update(690, 650, True, k_user=60)[0] == 699
    assert update(110, 150, False, k_user=60)[0] == 100


def test_level_bands() -> None:
    ratings = (50, 199, 200, 299, 300, 399, 400, 599, 600, 900)
    assert [level_for(r) for r in ratings] == [
        "A1", "A1", "A2", "A2", "B1", "B1", "B2", "C1", "C2", "C2",
    ]


def test_start_rating_is_a2() -> None:
    assert level_for(START_RATING) == "A2"
