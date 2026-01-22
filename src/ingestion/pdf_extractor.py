"""PDF and text extraction using pymupdf4llm."""

from pathlib import Path
from typing import Optional

import pymupdf4llm


def extract_text_from_pdf(pdf_path: str | Path) -> str:
    """Extract text from a PDF file using pymupdf4llm.

    Args:
        pdf_path: Path to the PDF file

    Returns:
        Extracted text in markdown format
    """
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    # Use pymupdf4llm for better LLM-friendly extraction
    result = pymupdf4llm.to_markdown(str(pdf_path))
    # pymupdf4llm can return str or list of dicts
    if isinstance(result, str):
        return result
    # If it's a list, join the text from each page
    return "\n\n".join(str(page.get("text", "")) for page in result)


def extract_text_from_file(file_path: str | Path) -> Optional[str]:
    """Extract text from a file based on its type.

    Args:
        file_path: Path to the file

    Returns:
        Extracted text or None if unsupported
    """
    file_path = Path(file_path)
    suffix = file_path.suffix.lower()

    if suffix == ".pdf":
        return extract_text_from_pdf(file_path)
    elif suffix in (".md", ".txt", ".text"):
        return file_path.read_text(encoding="utf-8")
    else:
        return None


def get_supported_extensions() -> list[str]:
    """Get list of supported file extensions."""
    return [".pdf", ".md", ".txt", ".text"]
