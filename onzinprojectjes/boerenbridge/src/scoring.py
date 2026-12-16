def score_tricks(predicted: int, taken: int, points_per_trick: int, bonus: int) -> int:
    """Reward an exact bid and deduct points for every trick off the bid."""
    difference = abs(taken - predicted)
    if difference == 0:
        return bonus + taken * points_per_trick
    return -difference * points_per_trick
