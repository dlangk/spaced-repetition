"""Metrics collection for SRS."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional

from ..srs.database import Database
from ..srs.models import Review


@dataclass
class DailyStats:
    """Statistics for a single day."""

    date: datetime
    reviews: int = 0
    correct: int = 0
    incorrect: int = 0
    new_cards_learned: int = 0
    avg_response_time_ms: float = 0


@dataclass
class OverallStats:
    """Overall statistics."""

    total_cards: int = 0
    total_reviews: int = 0
    cards_by_status: dict[str, int] = field(default_factory=dict)
    avg_ease_factor: float = 2.5
    retention_rate: float = 0
    streak_days: int = 0


class MetricsCollector:
    """Collects and computes metrics from review data."""

    def __init__(self, db: Database):
        self.db = db

    def get_daily_stats(self, days: int = 30) -> list[DailyStats]:
        """Get daily statistics for the past N days.

        Args:
            days: Number of days to look back

        Returns:
            List of DailyStats sorted by date
        """
        reviews = self.db.get_recent_reviews(days=days)

        # Group by date
        daily_map: dict[str, list[Review]] = {}
        for review in reviews:
            date_key = review.reviewed_at.date().isoformat()
            if date_key not in daily_map:
                daily_map[date_key] = []
            daily_map[date_key].append(review)

        # Build daily stats
        stats = []
        for date_str, day_reviews in sorted(daily_map.items()):
            correct = len([r for r in day_reviews if r.quality >= 3])
            incorrect = len(day_reviews) - correct
            avg_time = (
                sum(r.response_time_ms for r in day_reviews) / len(day_reviews)
                if day_reviews
                else 0
            )

            stats.append(
                DailyStats(
                    date=datetime.fromisoformat(date_str),
                    reviews=len(day_reviews),
                    correct=correct,
                    incorrect=incorrect,
                    avg_response_time_ms=avg_time,
                )
            )

        return stats

    def get_overall_stats(self) -> OverallStats:
        """Get overall statistics.

        Returns:
            OverallStats object
        """
        cards_by_status = self.db.count_cards_by_status()
        total_cards = sum(cards_by_status.values())
        total_reviews = self.db.get_total_reviews_count()
        avg_ease = self.db.get_average_ease_factor()

        # Calculate retention rate from recent reviews
        recent_reviews = self.db.get_recent_reviews(days=30)
        if recent_reviews:
            correct = len([r for r in recent_reviews if r.quality >= 3])
            retention_rate = correct / len(recent_reviews) * 100
        else:
            retention_rate = 0

        # Calculate streak
        streak = self._calculate_streak()

        return OverallStats(
            total_cards=total_cards,
            total_reviews=total_reviews,
            cards_by_status=cards_by_status,
            avg_ease_factor=avg_ease,
            retention_rate=retention_rate,
            streak_days=streak,
        )

    def _calculate_streak(self) -> int:
        """Calculate current review streak in days."""
        daily_stats = self.get_daily_stats(days=365)
        if not daily_stats:
            return 0

        # Check from today backwards
        today = datetime.now().date()
        streak = 0

        for i in range(365):
            check_date = today - timedelta(days=i)
            found = False
            for stat in daily_stats:
                if stat.date.date() == check_date and stat.reviews > 0:
                    found = True
                    break
            if found:
                streak += 1
            elif i == 0:
                # Today doesn't count if not reviewed yet
                continue
            else:
                break

        return streak

    def get_card_maturity_distribution(self) -> dict[str, int]:
        """Get distribution of cards by interval range.

        Returns:
            Dict mapping interval range to count
        """
        cards = self.db.get_all_cards()

        distribution = {
            "new": 0,
            "learning (<7d)": 0,
            "young (7-30d)": 0,
            "mature (>30d)": 0,
        }

        for card in cards:
            if card.status.value == "new":
                distribution["new"] += 1
            elif card.interval < 7:
                distribution["learning (<7d)"] += 1
            elif card.interval < 30:
                distribution["young (7-30d)"] += 1
            else:
                distribution["mature (>30d)"] += 1

        return distribution
