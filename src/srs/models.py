"""Data models for the SRS system."""

from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field
import uuid


class CardStatus(str, Enum):
    NEW = "new"
    LEARNING = "learning"
    REVIEW = "review"
    SUSPENDED = "suspended"


class CardType(str, Enum):
    BASIC = "basic"
    CLOZE = "cloze"
    REVERSED = "reversed"


class Card(BaseModel):
    """Flashcard model with SM-2 scheduling state."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    insight_id: Optional[str] = None
    front: str
    back: str
    card_type: CardType = CardType.BASIC

    # SM-2 state
    ease_factor: float = 2.5
    interval: int = 0  # days
    repetitions: int = 0
    status: CardStatus = CardStatus.NEW

    # Scheduling
    due_date: Optional[datetime] = None
    last_review: Optional[datetime] = None
    next_review: Optional[datetime] = None

    # Stats
    total_reviews: int = 0
    correct_reviews: int = 0

    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


class Review(BaseModel):
    """Review record for a card."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    card_id: str
    quality: int  # 1-4 rating
    response_time_ms: int = 0
    reviewed_at: datetime = Field(default_factory=datetime.now)

    # State snapshots
    ease_factor_before: float
    ease_factor_after: float
    interval_before: int
    interval_after: int


class Insight(BaseModel):
    """Extracted insight from content."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    source_file: str
    title: str
    content: str
    tags: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)
    card_ids: list[str] = Field(default_factory=list)


class ContentFile(BaseModel):
    """Tracked content file."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    path: str
    filename: str
    file_hash: str
    file_type: str
    processed: bool = False
    processed_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.now)


class SessionStats(BaseModel):
    """Statistics for a review session."""

    cards_reviewed: int = 0
    cards_new: int = 0
    cards_learning: int = 0
    cards_review: int = 0
    correct: int = 0
    incorrect: int = 0
    total_time_ms: int = 0
    started_at: datetime = Field(default_factory=datetime.now)
    ended_at: Optional[datetime] = None
