"""Content file registry and ingestion management."""

import hashlib
from datetime import datetime
from pathlib import Path
from typing import Iterator

from ..srs.database import Database
from ..srs.models import ContentFile
from .pdf_extractor import extract_text_from_file, get_supported_extensions


def compute_file_hash(file_path: Path) -> str:
    """Compute SHA-256 hash of a file."""
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


class ContentRegistry:
    """Manages content files and their processing state."""

    def __init__(self, content_dir: Path, db: Database):
        self.content_dir = Path(content_dir)
        self.db = db
        self.content_dir.mkdir(parents=True, exist_ok=True)

    def scan_for_new_files(self) -> list[ContentFile]:
        """Scan content directory for new files.

        Returns:
            List of newly registered content files
        """
        new_files = []
        extensions = get_supported_extensions()

        for ext in extensions:
            for file_path in self.content_dir.glob(f"**/*{ext}"):
                content_file = self._register_file(file_path)
                if content_file:
                    new_files.append(content_file)

        return new_files

    def _register_file(self, file_path: Path) -> ContentFile | None:
        """Register a file if it's new.

        Args:
            file_path: Path to the file

        Returns:
            ContentFile if new, None if already registered
        """
        file_hash = compute_file_hash(file_path)

        # Check if already registered
        existing = self.db.get_content_file_by_hash(file_hash)
        if existing:
            return None

        # Create new content file record
        content_file = ContentFile(
            path=str(file_path.absolute()),
            filename=file_path.name,
            file_hash=file_hash,
            file_type=file_path.suffix.lower(),
            processed=False,
            created_at=datetime.now(),
        )
        self.db.save_content_file(content_file)
        return content_file

    def get_unprocessed_files(self) -> list[ContentFile]:
        """Get all unprocessed content files."""
        return self.db.get_unprocessed_content_files()

    def extract_content(self, content_file: ContentFile) -> str | None:
        """Extract text content from a file.

        Args:
            content_file: The content file to extract from

        Returns:
            Extracted text or None if extraction failed
        """
        try:
            return extract_text_from_file(content_file.path)
        except Exception as e:
            print(f"Error extracting {content_file.filename}: {e}")
            return None

    def mark_processed(self, content_file: ContentFile) -> None:
        """Mark a content file as processed."""
        self.db.mark_content_file_processed(content_file.id)

    def iter_unprocessed_content(self) -> Iterator[tuple[ContentFile, str]]:
        """Iterate over unprocessed files with their extracted content.

        Yields:
            Tuples of (ContentFile, extracted_text)
        """
        for content_file in self.get_unprocessed_files():
            text = self.extract_content(content_file)
            if text:
                yield content_file, text
