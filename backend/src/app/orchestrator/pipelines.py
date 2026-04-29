"""Pipeline functions — coordinate tools for each API endpoint."""

import asyncio
import os
import tempfile
from typing import Any, AsyncGenerator, Dict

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
from app.schemas.common import ProgressUpdate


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
            yield ProgressUpdate(
                status=update.status,
                message=update.message,
                current=update.current,
                total=update.total,
                result=update.result,
                result_sections=(
                    tool_result_sections_to_api(update.result_sections)
                    if update.result_sections is not None
                    else None
                ),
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
            yield ProgressUpdate(
                status=update.status,
                message=update.message,
                current=update.current,
                total=update.total,
                result=update.result,
                result_sections=(
                    tool_result_sections_to_api(update.result_sections)
                    if update.result_sections is not None
                    else None
                ),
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
