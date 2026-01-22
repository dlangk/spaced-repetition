"""LLM-based insight extraction from content."""

import json
from pathlib import Path
from typing import Optional

import anthropic
from pydantic import BaseModel

from ..srs.models import Insight


class ExtractedInsight(BaseModel):
    """Insight extracted by LLM."""

    title: str
    content: str
    tags: list[str]


class InsightExtractor:
    """Extracts learning insights from content using Claude."""

    MODEL = "claude-sonnet-4-20250514"

    SYSTEM_PROMPT = """You are an expert at identifying key learning insights from educational content.
Your task is to extract the most important concepts, facts, and ideas that would be valuable for spaced repetition learning.

For each insight:
1. Give it a clear, concise title
2. Provide the core content that captures the key learning point
3. Add relevant tags for categorization

Focus on:
- Key concepts and definitions
- Important relationships and connections
- Facts that are worth memorizing
- Principles and rules
- Common misconceptions to address

Return your response as a JSON array of insights."""

    def __init__(self, insights_dir: Path, api_key: Optional[str] = None):
        self.insights_dir = Path(insights_dir)
        self.insights_dir.mkdir(parents=True, exist_ok=True)
        self.client = (
            anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()
        )

    def extract_insights(
        self, content: str, source_file: str, max_insights: int = 10
    ) -> list[Insight]:
        """Extract insights from content using Claude.

        Args:
            content: The text content to extract from
            source_file: Name of the source file
            max_insights: Maximum number of insights to extract

        Returns:
            List of extracted Insight objects
        """
        # Truncate content if too long
        max_chars = 100000
        if len(content) > max_chars:
            content = content[:max_chars] + "\n\n[Content truncated...]"

        prompt = f"""Extract up to {max_insights} key learning insights from the following content.
Return as a JSON array with objects containing "title", "content", and "tags" fields.

Content:
{content}

Return ONLY valid JSON array, no other text."""

        response = self.client.messages.create(
            model=self.MODEL,
            max_tokens=4096,
            system=self.SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )

        # Parse response - get text from first content block
        response_text = ""
        for block in response.content:
            if hasattr(block, "text"):
                response_text = getattr(block, "text")
                break
        try:
            # Try to extract JSON from response
            insights_data = json.loads(response_text)
        except json.JSONDecodeError:
            # Try to find JSON array in response
            start = response_text.find("[")
            end = response_text.rfind("]") + 1
            if start != -1 and end > start:
                insights_data = json.loads(response_text[start:end])
            else:
                return []

        # Create Insight objects
        insights = []
        for item in insights_data:
            insight = Insight(
                source_file=source_file,
                title=item.get("title", "Untitled"),
                content=item.get("content", ""),
                tags=item.get("tags", []),
            )
            insights.append(insight)

        return insights

    def save_insights(self, insights: list[Insight], source_file: str) -> Path:
        """Save insights to a JSON file.

        Args:
            insights: List of insights to save
            source_file: Name of the source file

        Returns:
            Path to the saved file
        """
        # Create filename from source
        base_name = Path(source_file).stem
        output_path = self.insights_dir / f"{base_name}_insights.json"

        # Convert to JSON-serializable format
        data = [insight.model_dump(mode="json") for insight in insights]

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)

        return output_path

    def load_insights(self, insights_file: Path) -> list[Insight]:
        """Load insights from a JSON file.

        Args:
            insights_file: Path to the insights JSON file

        Returns:
            List of Insight objects
        """
        with open(insights_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        return [Insight(**item) for item in data]

    def get_all_insight_files(self) -> list[Path]:
        """Get all insight files in the insights directory."""
        return list(self.insights_dir.glob("*_insights.json"))
