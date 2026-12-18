from dataclasses import replace

import pytest

from src.scoring import FORCED, MISERE, PIEKEN, RoundEntry, Settings, score_round

ORDER = ["a", "b", "c", "d"]
REGULAR = RoundEntry("9", "a", "clubs", "hearts", "b", 9)


@pytest.mark.parametrize(("tricks", "stake"), [(9, 10), (10, 13), (11, 16), (8, -13), (7, -16), (0, -37)])
def test_regular_stakes(tricks, stake):
    score = score_round(replace(REGULAR, tricks=tricks), Settings(), ORDER)
    assert score.points == {"a": stake, "b": stake, "c": -stake, "d": -stake}
    assert score.won == (tricks >= 9)
    assert score.difference == tricks - 9


@pytest.mark.parametrize("bid", ["9", "9 beter"])
def test_custom_stakes_and_no_bonus_for_hearts(bid):
    entry = RoundEntry(bid, "d", "hearts", "spades", "a", 12)
    score = score_round(entry, Settings(base_points=7, points_per_trick=2), ORDER)
    assert score.points == {"a": 13, "b": -13, "c": -13, "d": 13}


def test_forced_seven():
    entry = RoundEntry(FORCED, "d", "clubs", "diamonds", "c", 6)
    assert score_round(entry, Settings(), ORDER).points == {"a": 13, "b": 13, "c": -13, "d": -13}


@pytest.mark.parametrize("both", [True, False])
@pytest.mark.parametrize(("tricks", "stake"), [(8, 13), (7, 16)])
def test_exempt_partner_bidder_pays_each_opponent_in_full(both, tricks, stake):
    settings = Settings(exempt_partner=True, exempt_opponents=both)
    score = score_round(replace(REGULAR, tricks=tricks), settings, ORDER)
    assert score.points == {"a": -2 * stake, "b": 0, "c": stake, "d": stake}
    assert sum(score.points.values()) == 0


@pytest.mark.parametrize("both", [True, False])
def test_exempt_opponents(both):
    settings = Settings(exempt_partner=both, exempt_opponents=True)
    score = score_round(replace(REGULAR, tricks=10), settings, ORDER)
    assert score.points == {"a": 13, "b": 13, "c": 0, "d": 0}


@pytest.mark.parametrize(("bid", "tricks", "points"), [
    (PIEKEN, 1, 45), (PIEKEN, 0, -45), (PIEKEN, 2, -45), (PIEKEN, 13, -45),
    (MISERE, 0, 75), (MISERE, 1, -75), (MISERE, 13, -75),
])
def test_solo_exact_target_and_regular_exemptions_ignored(bid, tricks, points):
    settings = Settings(exempt_partner=True, exempt_opponents=True)
    score = score_round(RoundEntry(bid, "b", tricks=tricks), settings, ORDER)
    opponent = -points // 3
    assert score.points == {"a": opponent, "b": points, "c": opponent, "d": opponent}
    assert score.won == (points > 0)
    assert score.difference is None


@pytest.mark.parametrize(("bid", "tricks", "points"), [(PIEKEN, 1, 21), (MISERE, 1, -33)])
def test_custom_solo_stakes(bid, tricks, points):
    settings = Settings(pieken_points=7, misere_points=11)
    assert score_round(RoundEntry(bid, "a", tricks=tricks), settings, ORDER).points["a"] == points
