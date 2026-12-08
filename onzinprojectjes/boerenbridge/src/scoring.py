def score_tricks(predicted: int, taken: int, points_per_trick: int, bonus: int) -> int:
    """Award the bonus and points per trick for an exact prediction."""
    return bonus + taken * points_per_trick if taken == predicted else 0
