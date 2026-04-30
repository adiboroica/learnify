"""Quiz generator service — business logic for AI-powered quiz generation."""

import asyncio
import logging
from typing import AsyncGenerator, List

from libs.ai_client import create_provider
from libs.ai_chunking import format_ai_response, needs_chunking, chunk_content
from libs.markdown_formatter import format_section_title
from tools.quiz_generator.models import QuizRequest, ProgressUpdate, SectionResult

logger = logging.getLogger(__name__)


async def generate_quizzes(
    request: QuizRequest,
) -> AsyncGenerator[ProgressUpdate, None]:
    """Generate quizzes from sections and yield progress updates.

    Uses map-only strategy for large sections: generate a quiz for each
    chunk independently, then concatenate. No reduce phase needed since
    quiz questions are self-contained.
    """
    try:
        total = len(request.sections)
        quizzes = []
        result_sections: List[SectionResult] = []

        yield ProgressUpdate(
            status="started",
            message=f"Starting quiz generation for {total} sections",
            total=total,
        )

        for i, section in enumerate(request.sections, 1):
            yield ProgressUpdate(
                status="processing",
                message=f"Generating quiz for section {i}/{total}: {section.title}",
                current=i,
                total=total,
            )

            try:
                if needs_chunking(request.model, request.prompt, section.content):
                    # MAP-ONLY: generate quiz per chunk, concatenate
                    chunks = chunk_content(
                        request.model, request.prompt, section.content
                    )

                    yield ProgressUpdate(
                        status="chunking",
                        message=f"Section {i} split into {len(chunks)} chunks",
                        current=i,
                        total=total,
                    )

                    provider = create_provider(request.model)
                    chunk_quizzes = []
                    for j, chunk in enumerate(chunks, 1):
                        chunk_quiz = await asyncio.to_thread(
                            provider.generate,
                            request.prompt,
                            chunk,
                            request.model_params,
                        )
                        chunk_quizzes.append(f"## Part {j}\n\n{chunk_quiz}")

                    quiz = "\n\n".join(chunk_quizzes)
                else:
                    # Single-pass generation
                    provider = create_provider(request.model)
                    quiz = await asyncio.to_thread(
                        provider.generate,
                        request.prompt,
                        section.content,
                        request.model_params,
                    )

                quizzes.append(format_ai_response(quiz, section.title, section.level))
                result_sections.append(
                    SectionResult(level=section.level, title=section.title, content=quiz)
                )

            except Exception as e:
                logger.exception(
                    "Failed to generate quiz for section %d/%d (%r)",
                    i, total, section.title,
                )
                yield ProgressUpdate(
                    status="processing",
                    message=(
                        f"Error generating quiz for section {i} ({section.title!r}): "
                        f"{type(e).__name__}: {e}"
                    ),
                    current=i,
                    total=total,
                )
                error_title = format_section_title(section.title, section.level)
                quizzes.append(
                    f"{error_title}\n\n[Error: Could not generate quiz]"
                )
                result_sections.append(
                    SectionResult(
                        level=section.level,
                        title=section.title,
                        content="[Error: Could not generate quiz]",
                    )
                )

        final_result = "\n\n".join(quizzes)

        yield ProgressUpdate(
            status="complete",
            message="Quiz generation complete",
            current=total,
            total=total,
            result=final_result,
            result_sections=result_sections,
        )

    except asyncio.CancelledError:
        # Cooperative cancellation. Surface the sections that finished
        # before the cancel landed so the user keeps the AI work already
        # paid for. Re-raise to preserve cancellation semantics.
        done = len(result_sections)
        yield ProgressUpdate(
            status="cancelled",
            message=f"Cancelled at section {done}/{total}",
            current=done,
            total=total,
            result="\n\n".join(quizzes),
            result_sections=result_sections,
        )
        raise

    except Exception as e:
        yield ProgressUpdate(
            status="error",
            message=f"Quiz generation failed: {str(e)}",
        )
