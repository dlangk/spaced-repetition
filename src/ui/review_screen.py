"""Review screen for the SRS Textual app."""

import time
from typing import Optional

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Footer, Header, Label, ProgressBar, Static

from ..srs.models import Card
from ..srs.scheduler import Scheduler
from ..srs.sm2 import get_projected_interval, get_quality_label


class CardDisplay(Static):
    """Widget to display card content."""

    def __init__(self, content: str = "", revealed: bool = False, **kwargs):
        super().__init__(**kwargs)
        self._content = content
        self._revealed = revealed

    def compose(self) -> ComposeResult:
        yield Label(self._content, id="card-content")

    def update_content(self, content: str, revealed: bool = False) -> None:
        self._content = content
        self._revealed = revealed
        content_label = self.query_one("#card-content", Label)
        content_label.update(content)


class RatingButtons(Static):
    """Widget to show rating options."""

    def compose(self) -> ComposeResult:
        with Horizontal(id="rating-container"):
            yield Label("1: Again", classes="rating-button rating-1")
            yield Label("2: Hard", classes="rating-button rating-2")
            yield Label("3: Good", classes="rating-button rating-3")
            yield Label("4: Easy", classes="rating-button rating-4")


class SessionProgress(Static):
    """Widget to show session progress."""

    def __init__(self, total: int = 0, current: int = 0, **kwargs):
        super().__init__(**kwargs)
        self._total = total
        self._current = current

    def compose(self) -> ComposeResult:
        with Horizontal(id="progress-container"):
            yield Label(f"Progress: {self._current}/{self._total}", id="progress-label")
            yield ProgressBar(total=max(1, self._total), id="progress-bar")

    def update_progress(self, current: int, total: int) -> None:
        self._current = current
        self._total = total
        label = self.query_one("#progress-label", Label)
        label.update(f"Progress: {current}/{total}")
        bar = self.query_one("#progress-bar", ProgressBar)
        bar.total = max(1, total)
        bar.progress = current


class ReviewScreen(Screen):
    """Screen for reviewing flashcards."""

    CSS = """
    #card-container {
        width: 100%;
        height: 1fr;
        align: center middle;
        padding: 2;
    }

    #front-card, #back-card {
        width: 80%;
        height: auto;
        min-height: 10;
        padding: 2;
        border: solid green;
        background: $surface;
    }

    #front-card {
        border: solid cyan;
    }

    #back-card {
        border: solid yellow;
        margin-top: 1;
    }

    #card-content {
        text-align: center;
    }

    #rating-container {
        width: 100%;
        height: auto;
        align: center middle;
        padding: 1;
    }

    .rating-button {
        width: auto;
        padding: 0 2;
        margin: 0 1;
    }

    .rating-1 { color: red; }
    .rating-2 { color: orange; }
    .rating-3 { color: green; }
    .rating-4 { color: cyan; }

    #progress-container {
        width: 100%;
        height: auto;
        align: center middle;
        padding: 1;
    }

    #progress-label {
        width: auto;
        margin-right: 2;
    }

    #progress-bar {
        width: 50%;
    }

    #hint-label {
        text-align: center;
        color: $text-muted;
        margin-top: 1;
    }

    #stats-container {
        width: 100%;
        height: auto;
        align: center middle;
        padding: 1;
    }

    .stat-item {
        width: auto;
        padding: 0 2;
    }

    .correct { color: green; }
    .incorrect { color: red; }
    """

    BINDINGS = [
        Binding("space", "reveal", "Reveal Answer"),
        Binding("1", "rate_1", "Again"),
        Binding("2", "rate_2", "Hard"),
        Binding("3", "rate_3", "Good"),
        Binding("4", "rate_4", "Easy"),
        Binding("q", "quit_session", "Quit"),
    ]

    def __init__(self, scheduler: Scheduler, **kwargs):
        super().__init__(**kwargs)
        self.scheduler = scheduler
        self.current_card: Optional[Card] = None
        self.answer_revealed = False
        self.card_start_time: float = 0
        self.total_cards = 0
        self.reviewed_count = 0

    def compose(self) -> ComposeResult:
        yield Header()
        with Container(id="card-container"):
            with Vertical():
                yield CardDisplay(id="front-card")
                yield CardDisplay(id="back-card")
                yield Label("Press SPACE to reveal answer", id="hint-label")
                yield RatingButtons(id="rating-buttons")
                yield SessionProgress(id="session-progress")
                with Horizontal(id="stats-container"):
                    yield Label(
                        "Correct: 0", id="correct-stat", classes="stat-item correct"
                    )
                    yield Label(
                        "Incorrect: 0",
                        id="incorrect-stat",
                        classes="stat-item incorrect",
                    )
        yield Footer()

    def on_mount(self) -> None:
        """Initialize the review session."""
        self.total_cards = self.scheduler.remaining_cards()
        self._update_progress()
        self._show_next_card()
        # Hide rating buttons initially
        self.query_one("#rating-buttons").display = False

    def _show_next_card(self) -> None:
        """Display the next card."""
        self.current_card = self.scheduler.get_next_card()
        self.answer_revealed = False
        self.card_start_time = time.time()

        if self.current_card:
            front_display = self.query_one("#front-card", CardDisplay)
            front_display.update_content(self.current_card.front)

            back_display = self.query_one("#back-card", CardDisplay)
            back_display.update_content("???")
            back_display.display = False

            hint_label = self.query_one("#hint-label", Label)
            hint_label.update("Press SPACE to reveal answer")
            hint_label.display = True

            self.query_one("#rating-buttons").display = False
        else:
            self._show_session_complete()

    def _show_session_complete(self) -> None:
        """Show session complete message."""
        front_display = self.query_one("#front-card", CardDisplay)
        front_display.update_content("Session Complete!")

        back_display = self.query_one("#back-card", CardDisplay)
        back_display.display = False

        hint_label = self.query_one("#hint-label", Label)
        stats = self.scheduler.session_stats
        if stats:
            accuracy = (
                (stats.correct / stats.cards_reviewed * 100)
                if stats.cards_reviewed > 0
                else 0
            )
            hint_label.update(
                f"Reviewed: {stats.cards_reviewed} | "
                f"Correct: {stats.correct} | "
                f"Accuracy: {accuracy:.1f}%\n"
                "Press Q to quit"
            )
        else:
            hint_label.update("Press Q to quit")
        hint_label.display = True

        self.query_one("#rating-buttons").display = False

    def _update_progress(self) -> None:
        """Update progress display."""
        remaining = self.scheduler.remaining_cards()
        progress = self.query_one("#session-progress", SessionProgress)
        progress.update_progress(self.reviewed_count, self.total_cards)

        stats = self.scheduler.session_stats
        if stats:
            correct_label = self.query_one("#correct-stat", Label)
            correct_label.update(f"Correct: {stats.correct}")

            incorrect_label = self.query_one("#incorrect-stat", Label)
            incorrect_label.update(f"Incorrect: {stats.incorrect}")

    def action_reveal(self) -> None:
        """Reveal the answer."""
        if not self.current_card or self.answer_revealed:
            return

        self.answer_revealed = True

        back_display = self.query_one("#back-card", CardDisplay)
        back_display.update_content(self.current_card.back)
        back_display.display = True

        hint_label = self.query_one("#hint-label", Label)
        hint_label.update("Rate: 1=Again  2=Hard  3=Good  4=Easy")

        self.query_one("#rating-buttons").display = True

    def _rate_card(self, quality: int) -> None:
        """Rate the current card."""
        if not self.current_card or not self.answer_revealed:
            return

        response_time = int((time.time() - self.card_start_time) * 1000)
        self.scheduler.review_card(self.current_card, quality, response_time)

        self.reviewed_count += 1
        self._update_progress()
        self._show_next_card()

    def action_rate_1(self) -> None:
        self._rate_card(1)

    def action_rate_2(self) -> None:
        self._rate_card(2)

    def action_rate_3(self) -> None:
        self._rate_card(3)

    def action_rate_4(self) -> None:
        self._rate_card(4)

    def action_quit_session(self) -> None:
        """Quit the review session."""
        self.scheduler.end_session()
        self.app.exit()
