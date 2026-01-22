"""Statistics reporting and formatting."""

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .collector import DailyStats, MetricsCollector, OverallStats


class StatsReporter:
    """Formats and displays statistics."""

    def __init__(self, collector: MetricsCollector):
        self.collector = collector
        self.console = Console()

    def print_overview(self) -> None:
        """Print overview statistics."""
        stats = self.collector.get_overall_stats()

        table = Table(title="SRS Overview", show_header=False, padding=(0, 2))
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green", justify="right")

        table.add_row("Total Cards", str(stats.total_cards))
        table.add_row("Total Reviews", str(stats.total_reviews))
        table.add_row("Retention Rate", f"{stats.retention_rate:.1f}%")
        table.add_row("Avg Ease Factor", f"{stats.avg_ease_factor:.2f}")
        table.add_row("Current Streak", f"{stats.streak_days} days")

        self.console.print(table)

    def print_card_status(self) -> None:
        """Print card status distribution."""
        stats = self.collector.get_overall_stats()

        table = Table(title="Cards by Status", show_header=True)
        table.add_column("Status", style="cyan")
        table.add_column("Count", style="green", justify="right")
        table.add_column("Percentage", style="yellow", justify="right")

        total = stats.total_cards or 1
        for status, count in sorted(stats.cards_by_status.items()):
            pct = count / total * 100
            table.add_row(status.capitalize(), str(count), f"{pct:.1f}%")

        self.console.print(table)

    def print_maturity_distribution(self) -> None:
        """Print card maturity distribution."""
        dist = self.collector.get_card_maturity_distribution()
        total = sum(dist.values()) or 1

        table = Table(title="Card Maturity", show_header=True)
        table.add_column("Category", style="cyan")
        table.add_column("Count", style="green", justify="right")
        table.add_column("Percentage", style="yellow", justify="right")

        for category, count in dist.items():
            pct = count / total * 100
            table.add_row(category, str(count), f"{pct:.1f}%")

        self.console.print(table)

    def print_daily_stats(self, days: int = 7) -> None:
        """Print daily statistics."""
        daily = self.collector.get_daily_stats(days=days)

        if not daily:
            self.console.print("[yellow]No review data available[/yellow]")
            return

        table = Table(title=f"Daily Activity (Last {days} Days)", show_header=True)
        table.add_column("Date", style="cyan")
        table.add_column("Reviews", style="green", justify="right")
        table.add_column("Correct", style="green", justify="right")
        table.add_column("Incorrect", style="red", justify="right")
        table.add_column("Accuracy", style="yellow", justify="right")

        for stat in daily[-days:]:
            accuracy = (stat.correct / stat.reviews * 100) if stat.reviews > 0 else 0
            table.add_row(
                stat.date.strftime("%Y-%m-%d"),
                str(stat.reviews),
                str(stat.correct),
                str(stat.incorrect),
                f"{accuracy:.1f}%",
            )

        self.console.print(table)

    def print_full_report(self) -> None:
        """Print full statistics report."""
        self.console.print()
        self.print_overview()
        self.console.print()
        self.print_card_status()
        self.console.print()
        self.print_maturity_distribution()
        self.console.print()
        self.print_daily_stats(days=7)
        self.console.print()

    def print_due_summary(self, due_count: int, new_count: int) -> None:
        """Print summary of due cards."""
        panel = Panel(
            f"[cyan]Due for review:[/cyan] [green]{due_count}[/green]\n"
            f"[cyan]New cards available:[/cyan] [green]{new_count}[/green]",
            title="Today's Review",
        )
        self.console.print(panel)
