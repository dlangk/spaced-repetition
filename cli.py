#!/usr/bin/env python3
"""CLI entry point for SRS."""

from pathlib import Path

import click
from rich.console import Console

# Base paths
BASE_DIR = Path(__file__).parent
CONTENT_DIR = BASE_DIR / "content"
INSIGHTS_DIR = BASE_DIR / "insights"
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "srs.db"

console = Console()


def get_db():
    """Get database instance."""
    from src.srs.database import Database

    return Database(DB_PATH)


@click.group(invoke_without_command=True)
@click.pass_context
def main(ctx):
    """SRS - Spaced Repetition System with AI-powered card generation."""
    if ctx.invoked_subcommand is None:
        # Default to review
        ctx.invoke(review)


@main.command()
def ingest():
    """Process new files in content/ directory."""
    from src.ingestion.content_registry import ContentRegistry

    db = get_db()
    registry = ContentRegistry(CONTENT_DIR, db)

    console.print("[cyan]Scanning for new content files...[/cyan]")
    new_files = registry.scan_for_new_files()

    if not new_files:
        console.print("[yellow]No new files found.[/yellow]")
        return

    console.print(f"[green]Found {len(new_files)} new file(s):[/green]")
    for cf in new_files:
        console.print(f"  - {cf.filename}")

    console.print("\n[cyan]Extracting text content...[/cyan]")
    for cf in new_files:
        text = registry.extract_content(cf)
        if text:
            console.print(f"  [green]✓[/green] {cf.filename} ({len(text)} chars)")
        else:
            console.print(f"  [red]✗[/red] {cf.filename} (extraction failed)")

    console.print("\n[green]Ingestion complete.[/green]")
    console.print("Run [cyan]srs extract[/cyan] to extract insights from content.")


@main.command()
@click.option("--max-insights", "-m", default=10, help="Max insights per file")
def extract(max_insights: int):
    """Extract insights from content using Claude."""
    from src.extraction.insight_extractor import InsightExtractor
    from src.ingestion.content_registry import ContentRegistry

    db = get_db()
    registry = ContentRegistry(CONTENT_DIR, db)
    extractor = InsightExtractor(INSIGHTS_DIR)

    unprocessed = registry.get_unprocessed_files()
    if not unprocessed:
        console.print("[yellow]No unprocessed content files.[/yellow]")
        console.print("Run [cyan]srs ingest[/cyan] to add new files.")
        return

    console.print(f"[cyan]Processing {len(unprocessed)} file(s)...[/cyan]\n")

    total_insights = 0
    for cf in unprocessed:
        console.print(f"[cyan]Extracting from {cf.filename}...[/cyan]")

        text = registry.extract_content(cf)
        if not text:
            console.print(f"  [red]✗[/red] Could not extract text")
            continue

        try:
            insights = extractor.extract_insights(text, cf.filename, max_insights)
            if insights:
                output_path = extractor.save_insights(insights, cf.filename)
                console.print(
                    f"  [green]✓[/green] Extracted {len(insights)} insights -> {output_path.name}"
                )
                total_insights += len(insights)
                registry.mark_processed(cf)
            else:
                console.print(f"  [yellow]![/yellow] No insights extracted")
        except Exception as e:
            console.print(f"  [red]✗[/red] Error: {e}")

    console.print(
        f"\n[green]Extraction complete. Total insights: {total_insights}[/green]"
    )
    console.print("Run [cyan]srs generate[/cyan] to create flashcards.")


@main.command()
@click.option("--cards-per-insight", "-c", default=3, help="Cards per insight")
def generate(cards_per_insight: int):
    """Generate flashcards from insights using Claude."""
    from src.extraction.card_generator import CardGenerator
    from src.extraction.insight_extractor import InsightExtractor

    db = get_db()
    extractor = InsightExtractor(INSIGHTS_DIR)
    generator = CardGenerator(db)

    insight_files = extractor.get_all_insight_files()
    if not insight_files:
        console.print("[yellow]No insight files found.[/yellow]")
        console.print("Run [cyan]srs extract[/cyan] to extract insights first.")
        return

    console.print(f"[cyan]Processing {len(insight_files)} insight file(s)...[/cyan]\n")

    total_cards = 0
    for insight_file in insight_files:
        console.print(f"[cyan]Generating cards from {insight_file.name}...[/cyan]")

        try:
            insights = extractor.load_insights(insight_file)
            cards = generator.generate_cards_from_insights(insights, cards_per_insight)
            console.print(f"  [green]✓[/green] Generated {len(cards)} cards")
            total_cards += len(cards)
        except Exception as e:
            console.print(f"  [red]✗[/red] Error: {e}")

    console.print(f"\n[green]Generation complete. Total cards: {total_cards}[/green]")
    console.print("Run [cyan]srs review[/cyan] to start studying.")


@main.command()
@click.option("--new", "-n", default=20, help="Number of new cards to include")
def review(new: int):
    """Start a review session."""
    from src.srs.scheduler import Scheduler
    from src.ui.app import run_review

    db = get_db()
    scheduler = Scheduler(db)

    due_count = scheduler.get_due_count()
    new_count = scheduler.get_new_count()

    if due_count == 0 and new_count == 0:
        console.print("[yellow]No cards to review![/yellow]")
        console.print("Add content to [cyan]content/[/cyan] and run:")
        console.print("  [cyan]srs ingest[/cyan]")
        console.print("  [cyan]srs extract[/cyan]")
        console.print("  [cyan]srs generate[/cyan]")
        return

    console.print(
        f"[cyan]Due:[/cyan] {due_count} | [cyan]New:[/cyan] {min(new, new_count)}"
    )
    console.print("[dim]Starting review session...[/dim]\n")

    run_review(DB_PATH, new_cards=new)


@main.command()
def stats():
    """Show learning statistics."""
    from src.metrics.collector import MetricsCollector
    from src.metrics.reporter import StatsReporter

    db = get_db()
    collector = MetricsCollector(db)
    reporter = StatsReporter(collector)

    reporter.print_full_report()


@main.group()
def cards():
    """Card management commands."""
    pass


@cards.command(name="list")
@click.option("--limit", "-l", default=20, help="Max cards to show")
def cards_list(limit: int):
    """List all cards."""
    from rich.table import Table

    db = get_db()
    all_cards = db.get_all_cards()[:limit]

    if not all_cards:
        console.print("[yellow]No cards found.[/yellow]")
        return

    table = Table(title=f"Cards (showing {len(all_cards)})")
    table.add_column("ID", style="dim", max_width=8)
    table.add_column("Front", max_width=40)
    table.add_column("Status", style="cyan")
    table.add_column("Interval", style="green", justify="right")
    table.add_column("Ease", style="yellow", justify="right")

    for card in all_cards:
        table.add_row(
            card.id[:8],
            card.front[:40] + ("..." if len(card.front) > 40 else ""),
            card.status.value,
            f"{card.interval}d",
            f"{card.ease_factor:.2f}",
        )

    console.print(table)


@cards.command(name="due")
def cards_due():
    """Show cards due for review."""
    from rich.table import Table

    db = get_db()
    due_cards = db.get_due_cards(limit=50)

    if not due_cards:
        console.print("[green]No cards due for review![/green]")
        return

    table = Table(title=f"Cards Due ({len(due_cards)})")
    table.add_column("ID", style="dim", max_width=8)
    table.add_column("Front", max_width=50)
    table.add_column("Status", style="cyan")
    table.add_column("Due", style="yellow")

    for card in due_cards:
        due_str = card.due_date.strftime("%Y-%m-%d") if card.due_date else "Now"
        table.add_row(
            card.id[:8],
            card.front[:50] + ("..." if len(card.front) > 50 else ""),
            card.status.value,
            due_str,
        )

    console.print(table)


@main.command()
@click.argument("front")
@click.argument("back")
def add(front: str, back: str):
    """Add a card manually."""
    from src.srs.models import Card

    db = get_db()
    card = Card(front=front, back=back)
    db.save_card(card)

    console.print(f"[green]Card added:[/green] {card.id[:8]}")


if __name__ == "__main__":
    main()
