"""SQLite database layer for SRS."""

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from .models import Card, CardStatus, CardType, ContentFile, Review


class Database:
    """SQLite database for card storage and review tracking."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        """Initialize database schema."""
        with self._get_conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS cards (
                    id TEXT PRIMARY KEY,
                    insight_id TEXT,
                    front TEXT NOT NULL,
                    back TEXT NOT NULL,
                    card_type TEXT DEFAULT 'basic',
                    ease_factor REAL DEFAULT 2.5,
                    interval INTEGER DEFAULT 0,
                    repetitions INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'new',
                    due_date TEXT,
                    last_review TEXT,
                    next_review TEXT,
                    total_reviews INTEGER DEFAULT 0,
                    correct_reviews INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS reviews (
                    id TEXT PRIMARY KEY,
                    card_id TEXT NOT NULL,
                    quality INTEGER NOT NULL,
                    response_time_ms INTEGER DEFAULT 0,
                    reviewed_at TEXT NOT NULL,
                    ease_factor_before REAL NOT NULL,
                    ease_factor_after REAL NOT NULL,
                    interval_before INTEGER NOT NULL,
                    interval_after INTEGER NOT NULL,
                    FOREIGN KEY (card_id) REFERENCES cards(id)
                );

                CREATE TABLE IF NOT EXISTS content_files (
                    id TEXT PRIMARY KEY,
                    path TEXT NOT NULL UNIQUE,
                    filename TEXT NOT NULL,
                    file_hash TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    processed INTEGER DEFAULT 0,
                    processed_at TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_cards_status ON cards(status);
                CREATE INDEX IF NOT EXISTS idx_cards_due_date ON cards(due_date);
                CREATE INDEX IF NOT EXISTS idx_cards_insight_id ON cards(insight_id);
                CREATE INDEX IF NOT EXISTS idx_reviews_card_id ON reviews(card_id);
                CREATE INDEX IF NOT EXISTS idx_content_files_hash ON content_files(file_hash);
                """)

    def _dt_to_str(self, dt: datetime | None) -> str | None:
        return dt.isoformat() if dt else None

    def _str_to_dt(self, s: str | None) -> datetime | None:
        return datetime.fromisoformat(s) if s else None

    # Card operations
    def save_card(self, card: Card) -> None:
        """Insert or update a card."""
        card.updated_at = datetime.now()
        with self._get_conn() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO cards (
                    id, insight_id, front, back, card_type,
                    ease_factor, interval, repetitions, status,
                    due_date, last_review, next_review,
                    total_reviews, correct_reviews, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    card.id,
                    card.insight_id,
                    card.front,
                    card.back,
                    card.card_type.value,
                    card.ease_factor,
                    card.interval,
                    card.repetitions,
                    card.status.value,
                    self._dt_to_str(card.due_date),
                    self._dt_to_str(card.last_review),
                    self._dt_to_str(card.next_review),
                    card.total_reviews,
                    card.correct_reviews,
                    self._dt_to_str(card.created_at),
                    self._dt_to_str(card.updated_at),
                ),
            )

    def get_card(self, card_id: str) -> Optional[Card]:
        """Get a card by ID."""
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM cards WHERE id = ?", (card_id,)
            ).fetchone()
            if row:
                return self._row_to_card(row)
        return None

    def _row_to_card(self, row: sqlite3.Row) -> Card:
        return Card(
            id=row["id"],
            insight_id=row["insight_id"],
            front=row["front"],
            back=row["back"],
            card_type=CardType(row["card_type"]),
            ease_factor=row["ease_factor"],
            interval=row["interval"],
            repetitions=row["repetitions"],
            status=CardStatus(row["status"]),
            due_date=self._str_to_dt(row["due_date"]),
            last_review=self._str_to_dt(row["last_review"]),
            next_review=self._str_to_dt(row["next_review"]),
            total_reviews=row["total_reviews"],
            correct_reviews=row["correct_reviews"],
            created_at=self._str_to_dt(row["created_at"]) or datetime.now(),
            updated_at=self._str_to_dt(row["updated_at"]) or datetime.now(),
        )

    def get_due_cards(self, limit: int = 100) -> list[Card]:
        """Get cards due for review."""
        now = datetime.now().isoformat()
        with self._get_conn() as conn:
            rows = conn.execute(
                """
                SELECT * FROM cards
                WHERE status != 'suspended'
                AND (due_date IS NULL OR due_date <= ?)
                ORDER BY due_date ASC NULLS FIRST
                LIMIT ?
                """,
                (now, limit),
            ).fetchall()
            return [self._row_to_card(row) for row in rows]

    def get_new_cards(self, limit: int = 20) -> list[Card]:
        """Get new cards not yet reviewed."""
        with self._get_conn() as conn:
            rows = conn.execute(
                """
                SELECT * FROM cards
                WHERE status = 'new'
                ORDER BY created_at ASC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [self._row_to_card(row) for row in rows]

    def get_all_cards(self) -> list[Card]:
        """Get all cards."""
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM cards ORDER BY created_at DESC"
            ).fetchall()
            return [self._row_to_card(row) for row in rows]

    def count_cards_by_status(self) -> dict[str, int]:
        """Count cards by status."""
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) as count FROM cards GROUP BY status"
            ).fetchall()
            return {row["status"]: row["count"] for row in rows}

    def delete_card(self, card_id: str) -> None:
        """Delete a card and its reviews."""
        with self._get_conn() as conn:
            conn.execute("DELETE FROM reviews WHERE card_id = ?", (card_id,))
            conn.execute("DELETE FROM cards WHERE id = ?", (card_id,))

    # Review operations
    def save_review(self, review: Review) -> None:
        """Save a review record."""
        with self._get_conn() as conn:
            conn.execute(
                """
                INSERT INTO reviews (
                    id, card_id, quality, response_time_ms, reviewed_at,
                    ease_factor_before, ease_factor_after,
                    interval_before, interval_after
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    review.id,
                    review.card_id,
                    review.quality,
                    review.response_time_ms,
                    self._dt_to_str(review.reviewed_at),
                    review.ease_factor_before,
                    review.ease_factor_after,
                    review.interval_before,
                    review.interval_after,
                ),
            )

    def get_reviews_for_card(self, card_id: str) -> list[Review]:
        """Get all reviews for a card."""
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM reviews WHERE card_id = ? ORDER BY reviewed_at DESC",
                (card_id,),
            ).fetchall()
            return [
                Review(
                    id=row["id"],
                    card_id=row["card_id"],
                    quality=row["quality"],
                    response_time_ms=row["response_time_ms"],
                    reviewed_at=self._str_to_dt(row["reviewed_at"]) or datetime.now(),
                    ease_factor_before=row["ease_factor_before"],
                    ease_factor_after=row["ease_factor_after"],
                    interval_before=row["interval_before"],
                    interval_after=row["interval_after"],
                )
                for row in rows
            ]

    def get_recent_reviews(self, days: int = 7) -> list[Review]:
        """Get reviews from the last N days."""
        from datetime import timedelta

        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM reviews WHERE reviewed_at >= ? ORDER BY reviewed_at DESC",
                (cutoff,),
            ).fetchall()
            return [
                Review(
                    id=row["id"],
                    card_id=row["card_id"],
                    quality=row["quality"],
                    response_time_ms=row["response_time_ms"],
                    reviewed_at=self._str_to_dt(row["reviewed_at"]) or datetime.now(),
                    ease_factor_before=row["ease_factor_before"],
                    ease_factor_after=row["ease_factor_after"],
                    interval_before=row["interval_before"],
                    interval_after=row["interval_after"],
                )
                for row in rows
            ]

    # Content file operations
    def save_content_file(self, content_file: ContentFile) -> None:
        """Save a content file record."""
        with self._get_conn() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO content_files (
                    id, path, filename, file_hash, file_type,
                    processed, processed_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    content_file.id,
                    content_file.path,
                    content_file.filename,
                    content_file.file_hash,
                    content_file.file_type,
                    1 if content_file.processed else 0,
                    self._dt_to_str(content_file.processed_at),
                    self._dt_to_str(content_file.created_at),
                ),
            )

    def get_content_file_by_hash(self, file_hash: str) -> Optional[ContentFile]:
        """Get a content file by its hash."""
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM content_files WHERE file_hash = ?", (file_hash,)
            ).fetchone()
            if row:
                return ContentFile(
                    id=row["id"],
                    path=row["path"],
                    filename=row["filename"],
                    file_hash=row["file_hash"],
                    file_type=row["file_type"],
                    processed=bool(row["processed"]),
                    processed_at=self._str_to_dt(row["processed_at"]),
                    created_at=self._str_to_dt(row["created_at"]) or datetime.now(),
                )
        return None

    def get_unprocessed_content_files(self) -> list[ContentFile]:
        """Get content files that haven't been processed."""
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM content_files WHERE processed = 0"
            ).fetchall()
            return [
                ContentFile(
                    id=row["id"],
                    path=row["path"],
                    filename=row["filename"],
                    file_hash=row["file_hash"],
                    file_type=row["file_type"],
                    processed=bool(row["processed"]),
                    processed_at=self._str_to_dt(row["processed_at"]),
                    created_at=self._str_to_dt(row["created_at"]) or datetime.now(),
                )
                for row in rows
            ]

    def mark_content_file_processed(self, file_id: str) -> None:
        """Mark a content file as processed."""
        with self._get_conn() as conn:
            conn.execute(
                "UPDATE content_files SET processed = 1, processed_at = ? WHERE id = ?",
                (datetime.now().isoformat(), file_id),
            )

    # Statistics
    def get_total_reviews_count(self) -> int:
        """Get total number of reviews."""
        with self._get_conn() as conn:
            row = conn.execute("SELECT COUNT(*) as count FROM reviews").fetchone()
            return row["count"] if row else 0

    def get_average_ease_factor(self) -> float:
        """Get average ease factor across all cards."""
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT AVG(ease_factor) as avg FROM cards WHERE status != 'new'"
            ).fetchone()
            return row["avg"] if row and row["avg"] else 2.5
