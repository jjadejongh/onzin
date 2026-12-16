import pytest

from src.scoring import score_tricks


@pytest.mark.parametrize(("tricks", "points", "bonus", "expected"), [
    (0, 1, 10, 10),
    (2, 1, 10, 12),
    (3, 5, 10, 25),
    (3, 2, 7, 13),
    (1, 3, 0, 3),
])
def test_exact_prediction(tricks, points, bonus, expected):
    assert score_tricks(tricks, tricks, points, bonus) == expected


@pytest.mark.parametrize(("predicted", "taken", "points", "expected"), [
    (3, 2, 3, -3),
    (3, 4, 3, -3),
    (3, 1, 3, -6),
    (3, 5, 3, -6),
    (3, 0, 3, -9),
    (2, 1, 1, -1),
    (2, 3, 5, -5),
])
def test_missed_prediction(predicted, taken, points, expected):
    assert score_tricks(predicted, taken, points, 10) == expected
