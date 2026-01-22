# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Terminal-based spaced repetition system (SRS) with AI-powered flashcard generation. Uses Claude to extract insights from PDFs/documents and generate flashcards, with SM-2 algorithm for scheduling reviews.

## Commands

```bash
# Install in development mode
pip install -e .

# Run the CLI (default: starts review session)
srs

# Full workflow: ingest -> extract -> generate -> review
srs ingest          # Scan content/ for new PDFs/markdown
srs extract         # Extract insights using Claude API
srs generate        # Generate flashcards from insights
srs review          # Start TUI review session

# Other commands
srs stats           # Show learning statistics
srs cards list      # List all cards
srs cards due       # Show cards due for review
srs add "front" "back"  # Add card manually
```

## Architecture

```
cli.py              # Click-based CLI entry point, defines all commands
src/
├── srs/            # Core SRS logic
│   ├── models.py   # Pydantic models: Card, Review, Insight, ContentFile
│   ├── database.py # SQLite storage layer
│   ├── scheduler.py# Review session management
│   └── sm2.py      # SM-2 spaced repetition algorithm (1-4 rating scale)
├── ingestion/      # Content processing
│   ├── content_registry.py  # File tracking, deduplication via SHA-256
│   └── pdf_extractor.py     # Text extraction (pymupdf4llm)
├── extraction/     # AI-powered extraction
│   ├── insight_extractor.py # Claude API: content -> insights
│   └── card_generator.py    # Claude API: insights -> flashcards
├── ui/             # Textual TUI
│   └── review_screen.py     # Main review interface
└── metrics/        # Statistics
    ├── collector.py # Data aggregation
    └── reporter.py  # Rich table output
```

**Data flow:** PDF/MD files in `content/` -> ingestion registers files -> extraction creates insights in `insights/` -> card generation saves to SQLite in `data/srs.db`

## Key Patterns

- Models use Pydantic v2 with `model_dump(mode="json")` for serialization
- Database uses raw SQLite with connection per operation (`_get_conn()`)
- Claude API calls return `response.content[0].text` - always parse JSON from response
- SM-2 uses 1-4 rating scale (mapped internally to 0-5)
- TUI uses Textual framework with Screen-based navigation

## Environment

- Requires `ANTHROPIC_API_KEY` for extraction/generation commands
- Uses Claude model `claude-sonnet-4-20250514`
- Data stored in `data/srs.db`, insights in `insights/`
