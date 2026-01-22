"""SM-2 spaced repetition algorithm implementation.

The SM-2 algorithm calculates the optimal review interval based on
how well the user remembered the card.

Rating scale (1-4):
- 1 (Again): Complete blackout, reset card
- 2 (Hard): Significant difficulty, reduce interval
- 3 (Good): Correct with some hesitation
- 4 (Easy): Perfect recall, bonus multiplier
"""

from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass
class SM2Result:
    """Result of SM-2 calculation."""

    ease_factor: float
    interval: int  # days
    repetitions: int
    next_review: datetime


# Map 1-4 rating to SM-2 quality (0-5)
QUALITY_MAP = {
    1: 0,  # Again -> complete blackout
    2: 2,  # Hard -> incorrect but remembered on seeing answer
    3: 4,  # Good -> correct with difficulty
    4: 5,  # Easy -> perfect response
}

# Minimum ease factor
MIN_EASE_FACTOR = 1.3

# Interval modifiers for different ratings
INTERVAL_MODIFIERS = {
    1: 0,  # Reset
    2: 0.5,  # Hard - reduce interval
    3: 1.0,  # Good - normal progression
    4: 1.3,  # Easy - bonus
}


def calculate_sm2(
    quality: int,
    ease_factor: float,
    interval: int,
    repetitions: int,
) -> SM2Result:
    """Calculate the next review interval using SM-2 algorithm.

    Args:
        quality: User rating 1-4
        ease_factor: Current ease factor (starts at 2.5)
        interval: Current interval in days
        repetitions: Number of consecutive correct reviews

    Returns:
        SM2Result with updated values
    """
    # Validate quality
    if quality not in (1, 2, 3, 4):
        raise ValueError(f"Quality must be 1-4, got {quality}")

    # Map to SM-2 quality scale
    q = QUALITY_MAP[quality]

    # Calculate new ease factor
    # EF' = EF + (0.1 - (5-q) * (0.08 + (5-q) * 0.02))
    new_ease_factor = ease_factor + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))
    new_ease_factor = max(MIN_EASE_FACTOR, new_ease_factor)

    # Calculate new interval and repetitions
    if quality == 1:
        # Failed - reset
        new_interval = 1
        new_repetitions = 0
    else:
        # Passed
        new_repetitions = repetitions + 1

        if new_repetitions == 1:
            new_interval = 1
        elif new_repetitions == 2:
            new_interval = 6
        else:
            # I(n) = I(n-1) * EF * modifier
            modifier = INTERVAL_MODIFIERS[quality]
            new_interval = max(1, round(interval * new_ease_factor * modifier))

    # Calculate next review date
    next_review = datetime.now() + timedelta(days=new_interval)

    return SM2Result(
        ease_factor=round(new_ease_factor, 2),
        interval=new_interval,
        repetitions=new_repetitions,
        next_review=next_review,
    )


def get_quality_label(quality: int) -> str:
    """Get human-readable label for quality rating."""
    labels = {
        1: "Again",
        2: "Hard",
        3: "Good",
        4: "Easy",
    }
    return labels.get(quality, "Unknown")


def get_projected_interval(
    quality: int,
    ease_factor: float,
    interval: int,
    repetitions: int,
) -> str:
    """Get a human-readable projection of next interval."""
    result = calculate_sm2(quality, ease_factor, interval, repetitions)
    days = result.interval

    if days == 1:
        return "1 day"
    elif days < 7:
        return f"{days} days"
    elif days < 30:
        weeks = days // 7
        return f"{weeks} week{'s' if weeks > 1 else ''}"
    elif days < 365:
        months = days // 30
        return f"{months} month{'s' if months > 1 else ''}"
    else:
        years = days // 365
        return f"{years} year{'s' if years > 1 else ''}"
