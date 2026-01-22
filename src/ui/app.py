"""Main Textual application for SRS."""

from pathlib import Path

from textual.app import App

from ..srs.database import Database
from ..srs.scheduler import Scheduler
from .review_screen import ReviewScreen


class SRSApp(App):
    """Spaced Repetition System terminal application."""

    TITLE = "SRS - Spaced Repetition System"
    CSS = """
    Screen {
        background: $surface;
    }
    """

    def __init__(self, db_path: Path, new_cards: int = 20, **kwargs):
        super().__init__(**kwargs)
        self.db = Database(db_path)
        self.scheduler = Scheduler(self.db)
        self.new_cards = new_cards

    def on_mount(self) -> None:
        """Start review session on mount."""
        self.scheduler.start_session(new_cards=self.new_cards)
        self.push_screen(ReviewScreen(self.scheduler))


def run_review(db_path: Path, new_cards: int = 20) -> None:
    """Run the review application.

    Args:
        db_path: Path to the SQLite database
        new_cards: Number of new cards to include
    """
    app = SRSApp(db_path, new_cards=new_cards)
    app.run()
