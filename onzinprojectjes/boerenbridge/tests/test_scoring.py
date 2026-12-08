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


@pytest.mark.parametrize(("predicted", "taken"), [(2, 1), (2, 3)])
def test_missed_prediction(predicted, taken):
    assert score_tricks(predicted, taken, 5, 10) == 0
