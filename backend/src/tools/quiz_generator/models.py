"""Data models for the quiz generator."""

from dataclasses import dataclass, field
from typing import Any

from libs.ai_client import ContentBlock


@dataclass
class Section:
    """A section to generate a quiz from."""

    title: str
    level: int
    content: list[ContentBlock]  # AI-client-format text/image blocks


@dataclass
class QuizRequest:
    """Request for quiz generation."""

    sections: list[Section]
    model: str
    prompt: str
    model_params: dict[str, Any] = field(default_factory=dict)


@dataclass
class SectionResult:
    """A per-section quiz result (flat — orchestrator nests before sending out)."""

    level: int
    title: str
    content: str


@dataclass
class ProgressUpdate:
    """Progress update yielded during processing."""

    status: str  # started, processing, chunking, complete, cancelled, error
    message: str
    current: int | None = None
    total: int | None = None
    result: str | None = None
    result_sections: list[SectionResult] | None = None
