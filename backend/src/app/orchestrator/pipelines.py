"""Pipeline functions — coordinate tools for each API endpoint."""

import asyncio
import os
import tempfile
from pathlib import Path
from typing import Any, AsyncGenerator, Dict, List, Optional

from tools.file_processor import get_extractor
from tools.image_extractor import extract_images as extract_images_tool
from tools.summarizer.models import SummarizeRequest as SummarizerInput, Section as SummarizerSection
from tools.summarizer.service import summarize_sections
from tools.quiz_generator.models import QuizRequest as QuizInput, Section as QuizSection
from tools.quiz_generator.service import generate_quizzes

from app.orchestrator.converters import (
    file_sections_to_response,
    file_sections_to_ai_input,
    tool_result_sections_to_api,
)
from app.schemas.extract import ExtractResponse
from app.schemas.common import ProgressUpdate, ResultSection


def _doc_title(metadata_title: Optional[str], filename: str) -> str:
    """Pick the best title for the document. Falls back to the filename
    stem when the document's metadata didn't carry a title."""
    title = (metadata_title or "").strip()
    return title or Path(filename).stem


def _author_line(author: Optional[str]) -> str:
    a = (author or "").strip()
    return f"*by {a}*" if a else ""


def _prefix_with_title(markdown: str, title: str, author: Optional[str]) -> str:
    """Add a `# Title` heading (and optional `*by Author*`) to the top of
    a result markdown blob."""
    parts = [f"# {title}"]
    line = _author_line(author)
    if line:
        parts.append(line)
    parts.append(markdown)
    return "\n\n".join(parts)


def _wrap_in_doc_root(
    sections: List[ResultSection], title: str, author: Optional[str]
) -> ResultSection:
    """Wrap the per-chapter result tree in a single `level=0` doc-title
    root so the JSON download mirrors the markdown's leading title.

    Returns a single ResultSection because there's always exactly one
    root per document — surrounding it in a list-of-one would just be
    redundant noise in the wire format.
    """
    return ResultSection(
        level=0,
        title=title,
        content=_author_line(author),
        children=sections,
    )


def extract_document(
    file_bytes: bytes,
    filename: str,
    max_depth: int = 1,
    include_images: bool = True,
    image_dpi: int = 300,
) -> ExtractResponse:
    """Pipeline: File → File processor → JSON response.

    Synchronous — file parsing is CPU/IO-bound; callers running in an event
    loop should wrap this in `asyncio.to_thread(...)` to avoid blocking it.
    """
    file_path = _save_temp_file(file_bytes, filename)
    try:
        extractor = get_extractor(file_path)
        sections = extractor.extract_text_by_sections(
            max_depth=max_depth,
            include_images=include_images,
            image_dpi=image_dpi,
        )
        metadata = extractor.get_metadata()
        return file_sections_to_response(sections, metadata)
    finally:
        os.unlink(file_path)


async def summarize_document(
    file_bytes: bytes,
    filename: str,
    model: str,
    prompt: str,
    max_depth: int = 1,
    include_images: bool = True,
    image_dpi: int = 300,
    model_params: Dict[str, Any] | None = None,
) -> AsyncGenerator[ProgressUpdate, None]:
    """Pipeline: File → File processor → Summarizer → SSE response.

    Extraction runs on a worker thread (`asyncio.to_thread`) so the long-blocking
    parse doesn't stall the event loop while other SSE streams are running
    (audit H6).
    """
    file_path = _save_temp_file(file_bytes, filename)
    try:
        extractor = get_extractor(file_path)
        sections = await asyncio.to_thread(
            extractor.extract_text_by_sections,
            max_depth=max_depth,
            include_images=include_images,
            image_dpi=image_dpi,
        )
        metadata = extractor.get_metadata()
        doc_title = _doc_title(metadata.title, filename)
        author = metadata.author

        ai_sections = file_sections_to_ai_input(sections)

        request = SummarizerInput(
            sections=[
                SummarizerSection(
                    title=s["title"],
                    level=s["level"],
                    content=s["content"],
                )
                for s in ai_sections
            ],
            model=model,
            prompt=prompt,
            model_params=model_params or {},
        )

        async for update in summarize_sections(request):
            api_result = update.result
            api_section: Optional[ResultSection] = None
            if update.result_sections is not None:
                api_section = _wrap_in_doc_root(
                    tool_result_sections_to_api(update.result_sections),
                    doc_title,
                    author,
                ) if update.status in ("complete", "cancelled") else None
            if update.status in ("complete", "cancelled") and api_result is not None:
                api_result = _prefix_with_title(api_result, doc_title, author)
            yield ProgressUpdate(
                status=update.status,
                message=update.message,
                current=update.current,
                total=update.total,
                result=api_result,
                result_section=api_section,
            )
    finally:
        os.unlink(file_path)


async def generate_quiz(
    file_bytes: bytes,
    filename: str,
    model: str,
    prompt: str,
    max_depth: int = 1,
    include_images: bool = True,
    image_dpi: int = 300,
    model_params: Dict[str, Any] | None = None,
) -> AsyncGenerator[ProgressUpdate, None]:
    """Pipeline: File → File processor → Quiz generator → SSE response.

    Extraction runs on a worker thread — see `summarize_document` (audit H6).
    """
    file_path = _save_temp_file(file_bytes, filename)
    try:
        extractor = get_extractor(file_path)
        sections = await asyncio.to_thread(
            extractor.extract_text_by_sections,
            max_depth=max_depth,
            include_images=include_images,
            image_dpi=image_dpi,
        )
        metadata = extractor.get_metadata()
        doc_title = _doc_title(metadata.title, filename)
        author = metadata.author

        ai_sections = file_sections_to_ai_input(sections)

        request = QuizInput(
            sections=[
                QuizSection(
                    title=s["title"],
                    level=s["level"],
                    content=s["content"],
                )
                for s in ai_sections
            ],
            model=model,
            prompt=prompt,
            model_params=model_params or {},
        )

        async for update in generate_quizzes(request):
            api_result = update.result
            api_section: Optional[ResultSection] = None
            if update.result_sections is not None:
                api_section = _wrap_in_doc_root(
                    tool_result_sections_to_api(update.result_sections),
                    doc_title,
                    author,
                ) if update.status in ("complete", "cancelled") else None
            if update.status in ("complete", "cancelled") and api_result is not None:
                api_result = _prefix_with_title(api_result, doc_title, author)
            yield ProgressUpdate(
                status=update.status,
                message=update.message,
                current=update.current,
                total=update.total,
                result=api_result,
                result_section=api_section,
            )
    finally:
        os.unlink(file_path)


def extract_images(
    file_bytes: bytes,
    filename: str,
    image_dpi: int = 300,
) -> bytes:
    """Pipeline: File → Image extractor → ZIP response.

    Synchronous — see `extract_document` for why; callers in an event loop
    should wrap this in `asyncio.to_thread(...)`.
    """
    file_path = _save_temp_file(file_bytes, filename)
    try:
        return extract_images_tool(file_path, image_dpi=image_dpi)
    finally:
        os.unlink(file_path)


def _save_temp_file(file_bytes: bytes, filename: str) -> str:
    """Save uploaded file to a temp location, return the path."""
    _, ext = os.path.splitext(filename)
    fd, path = tempfile.mkstemp(suffix=ext)
    os.write(fd, file_bytes)
    os.close(fd)
    return path
