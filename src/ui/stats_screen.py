"""Statistics display screen."""

from datetime import datetime, timedelta
from typing import Optional

from rich.table import Table
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container, Vertical
from textual.screen import Screen
from textual.widgets import Footer, Header, Static

from ..srs.database import Database


class StatsTable(Static):
    """Widget to display statistics table."""

    def __init__(self, db: Database, **kwargs):
        super().__init__(**kwargs)
        self.db = db

    def compose(self) -> ComposeResult:
        yield Static(id="stats-content")

    def on_mount(self) -> None:
        self._update_stats()

    def _update_stats(self) -> None:
        content = self.query_one("#stats-content", Static)

        # Get card counts by status
        status_counts = self.db.count_cards_by_status()
        total_cards = sum(status_counts.values())

        # Get review stats
        total_reviews = self.db.get_total_reviews_count()
        avg_ease = self.db.get_average_ease_factor()

        # Get recent reviews
        recent_reviews = self.db.get_recent_reviews(days=7)
        reviews_today = len(
            [r for r in recent_reviews if r.reviewed_at.date() == datetime.now().date()]
        )
        reviews_week = len(recent_reviews)

        # Calculate accuracy from recent reviews
        correct_recent = len([r for r in recent_reviews if r.quality >= 3])
        accuracy = (correct_recent / len(recent_reviews) * 100) if recent_reviews else 0

        # Build stats display
        table = Table(title="SRS Statistics", show_header=True)
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")

        table.add_row("Total Cards", str(total_cards))
        table.add_row("New Cards", str(status_counts.get("new", 0)))
        table.add_row("Learning", str(status_counts.get("learning", 0)))
        table.add_row("Review", str(status_counts.get("review", 0)))
        table.add_row("Suspended", str(status_counts.get("suspended", 0)))
        table.add_row("", "")
        table.add_row("Total Reviews", str(total_reviews))
        table.add_row("Reviews Today", str(reviews_today))
        table.add_row("Reviews (7 days)", str(reviews_week))
        table.add_row("Accuracy (7 days)", f"{accuracy:.1f}%")
        table.add_row("Avg Ease Factor", f"{avg_ease:.2f}")

        content.update(table)


class StatsScreen(Screen):
    """Screen for displaying statistics."""

    CSS = """
    #stats-container {
        width: 100%;
        height: 1fr;
        align: center middle;
        padding: 2;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("r", "refresh", "Refresh"),
    ]

    def __init__(self, db: Database, **kwargs):
        super().__init__(**kwargs)
        self.db = db

    def compose(self) -> ComposeResult:
        yield Header()
        with Container(id="stats-container"):
            yield StatsTable(self.db, id="stats-table")
        yield Footer()

    def action_quit(self) -> None:
        self.app.exit()

    def action_refresh(self) -> None:
        stats_table = self.query_one("#stats-table", StatsTable)
        stats_table._update_stats()
