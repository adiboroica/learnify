"""Summarizer service — business logic for AI-powered summarization."""

import asyncio
import logging
from typing import AsyncGenerator, List

from libs.ai_client import create_provider
from libs.ai_chunking import format_ai_response, needs_chunking, chunk_content
from libs.markdown_formatter import format_section_title
from tools.summarizer.models import SummarizeRequest, ProgressUpdate, SectionResult

logger = logging.getLogger(__name__)

# Default prompt for the reduce phase (combining partial summaries)
COMBINE_PROMPT = """You are a skilled summarizer that combines partial summaries into a cohesive whole.

You will receive multiple partial summaries from different chunks of the same section. Combine them into a single, coherent summary.

Guidelines:
- Maintain key points from each partial summary
- Remove redundancy where sections overlap
- Ensure logical flow between combined parts
- Preserve important details, facts, and figures
- Match the formatting style of the input summaries"""


async def summarize_sections(
    request: SummarizeRequest,
) -> AsyncGenerator[ProgressUpdate, None]:
    """Summarize sections and yield progress updates.

    Uses map-reduce for sections that exceed the context window:
    - Map: summarize each chunk independently
    - Reduce: combine partial summaries into a coherent whole
    """
    try:
        total = len(request.sections)
        summaries = []
        result_sections: List[SectionResult] = []

        yield ProgressUpdate(
            status="started",
            message=f"Starting summarization of {total} sections",
            total=total,
        )

        for i, section in enumerate(request.sections, 1):
            yield ProgressUpdate(
                status="processing",
                message=f"Summarizing section {i}/{total}: {section.title}",
                current=i,
                total=total,
            )

            try:
                if needs_chunking(request.model, request.prompt, section.content):
                    # MAP phase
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
                    chunk_summaries = []
                    for chunk in chunks:
                        chunk_summary = await asyncio.to_thread(
                            provider.generate,
                            request.prompt,
                            chunk,
                            request.model_params,
                        )
                        chunk_summaries.append(chunk_summary)

                    # REDUCE phase
                    yield ProgressUpdate(
                        status="reducing",
                        message=f"Combining {len(chunks)} chunk summaries for section {i}",
                        current=i,
                        total=total,
                    )

                    combined_input = "\n\n---\n\n".join(chunk_summaries)
                    summary = await asyncio.to_thread(
                        provider.generate,
                        COMBINE_PROMPT,
                        f"# Partial summaries for: {section.title}\n\n{combined_input}",
                        request.model_params,
                    )
                else:
                    # Single-pass summarization
                    provider = create_provider(request.model)
                    summary = await asyncio.to_thread(
                        provider.generate,
                        request.prompt,
                        section.content,
                        request.model_params,
                    )

                summaries.append(format_ai_response(summary, section.title, section.level))
                result_sections.append(
                    SectionResult(level=section.level, title=section.title, content=summary)
                )

            except Exception as e:
                logger.exception(
                    "Failed to summarize section %d/%d (%r)",
                    i, total, section.title,
                )
                yield ProgressUpdate(
                    status="processing",
                    message=(
                        f"Error summarizing section {i} ({section.title!r}): "
                        f"{type(e).__name__}: {e}"
                    ),
                    current=i,
                    total=total,
                )
                error_title = format_section_title(section.title, section.level)
                summaries.append(
                    f"{error_title}\n\n[Error: Could not summarize this section]"
                )
                result_sections.append(
                    SectionResult(
                        level=section.level,
                        title=section.title,
                        content="[Error: Could not summarize this section]",
                    )
                )

        final_result = "\n\n".join(summaries)

        yield ProgressUpdate(
            status="complete",
            message="Summarization complete",
            current=total,
            total=total,
            result=final_result,
            result_sections=result_sections,
        )

    except asyncio.CancelledError:
        # Cooperative cancellation. Hand back whatever sections finished
        # before the cancel arrived so the user keeps the AI work that was
        # already paid for. Re-raise so the surrounding task is properly
        # cancelled (Python idiom — catching CancelledError without re-
        # raising hides cancellation from the event loop).
        done = len(result_sections)
        yield ProgressUpdate(
            status="cancelled",
            message=f"Cancelled at section {done}/{total}",
            current=done,
            total=total,
            result="\n\n".join(summaries),
            result_sections=result_sections,
        )
        raise

    except Exception as e:
        yield ProgressUpdate(
            status="error",
            message=f"Summarization failed: {str(e)}",
        )
