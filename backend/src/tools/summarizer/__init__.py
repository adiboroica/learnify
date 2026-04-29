"""Summarizer — AI-powered chapter summarization."""

from tools.summarizer.service import summarize_sections
from tools.summarizer.models import SummarizeRequest, Section, ProgressUpdate

__all__ = ["summarize_sections", "SummarizeRequest", "Section", "ProgressUpdate"]
