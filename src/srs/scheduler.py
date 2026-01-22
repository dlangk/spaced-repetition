"""Review scheduler for SRS."""

from datetime import datetime
from typing import Optional

from .database import Database
from .models import Card, CardStatus, Review, SessionStats
from .sm2 import calculate_sm2


class Scheduler:
    """Manages card scheduling and review sessions."""

    def __init__(self, db: Database):
        self.db = db
        self.session_stats: Optional[SessionStats] = None
        self._current_queue: list[Card] = []

    def start_session(self, new_cards: int = 20, review_limit: int = 100) -> None:
        """Start a new review session."""
        self.session_stats = SessionStats()

        # Get due cards first, then new cards
        due_cards = self.db.get_due_cards(limit=review_limit)
        new_card_list = self.db.get_new_cards(limit=new_cards)

        # Combine: due cards first, then new cards
        self._current_queue = due_cards + new_card_list

        # Update stats
        for card in self._current_queue:
            if card.status == CardStatus.NEW:
                self.session_stats.cards_new += 1
            elif card.status == CardStatus.LEARNING:
                self.session_stats.cards_learning += 1
            else:
                self.session_stats.cards_review += 1

    def get_next_card(self) -> Optional[Card]:
        """Get the next card to review."""
        if not self._current_queue:
            return None
        return self._current_queue[0]

    def review_card(self, card: Card, quality: int, response_time_ms: int = 0) -> Card:
        """Process a card review and update its schedule.

        Args:
            card: The card being reviewed
            quality: Rating 1-4
            response_time_ms: Time taken to respond

        Returns:
            Updated card
        """
        # Store old values for review record
        ease_before = card.ease_factor
        interval_before = card.interval

        # Calculate new SM-2 values
        result = calculate_sm2(
            quality=quality,
            ease_factor=card.ease_factor,
            interval=card.interval,
            repetitions=card.repetitions,
        )

        # Update card
        card.ease_factor = result.ease_factor
        card.interval = result.interval
        card.repetitions = result.repetitions
        card.next_review = result.next_review
        card.due_date = result.next_review
        card.last_review = datetime.now()
        card.total_reviews += 1

        # Update status
        if quality == 1:
            card.status = CardStatus.LEARNING
        elif card.repetitions >= 2:
            card.status = CardStatus.REVIEW
            if quality >= 3:
                card.correct_reviews += 1
        else:
            card.status = CardStatus.LEARNING
            if quality >= 3:
                card.correct_reviews += 1

        # Save card
        self.db.save_card(card)

        # Create review record
        review = Review(
            card_id=card.id,
            quality=quality,
            response_time_ms=response_time_ms,
            ease_factor_before=ease_before,
            ease_factor_after=card.ease_factor,
            interval_before=interval_before,
            interval_after=card.interval,
        )
        self.db.save_review(review)

        # Update session stats
        if self.session_stats:
            self.session_stats.cards_reviewed += 1
            self.session_stats.total_time_ms += response_time_ms
            if quality >= 3:
                self.session_stats.correct += 1
            else:
                self.session_stats.incorrect += 1

        # Remove from queue
        if self._current_queue and self._current_queue[0].id == card.id:
            self._current_queue.pop(0)

        # If failed, add back to end of queue for re-review
        if quality == 1:
            self._current_queue.append(card)

        return card

    def remaining_cards(self) -> int:
        """Get number of remaining cards in session."""
        return len(self._current_queue)

    def end_session(self) -> Optional[SessionStats]:
        """End the current session and return stats."""
        if self.session_stats:
            self.session_stats.ended_at = datetime.now()
            stats = self.session_stats
            self.session_stats = None
            self._current_queue = []
            return stats
        return None

    def get_due_count(self) -> int:
        """Get count of cards due for review."""
        return len(self.db.get_due_cards(limit=1000))

    def get_new_count(self) -> int:
        """Get count of new cards."""
        return len(self.db.get_new_cards(limit=1000))
