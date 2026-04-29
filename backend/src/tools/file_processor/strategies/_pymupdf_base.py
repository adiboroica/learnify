"""Base class for PyMuPDF-based extractors (PDF, MOBI).

Uses pymupdf4llm for rich markdown formatting and pymupdf block positions
to restore correct text/image ordering.
"""

import re
from typing import List

import pymupdf
import pymupdf4llm
from pymupdf4llm.helpers.pymupdf_rag import TocHeaders

from tools.file_processor.models import FileSection, TextBlock, ImageBlock, ContentBlock, Metadata
from tools.file_processor.utils import (
    validate_max_depth,
    create_full_document_section,
    extract_content_blocks,
)


# Cache compiled heading patterns so deep TOCs don't recompile per section.
_HEADING_PATTERNS_CACHE: dict[str, "re.Pattern[str]"] = {}


def _heading_position(full_text: str, title: str, search_from: int = 0) -> int:
    """Return the offset of the first markdown heading line that contains ``title``.

    pymupdf4llm emits actual chapter headings as ``## **Title**`` (or
    ``## **N.M Title**`` for sub-sections), while the printed table-of-contents
    in books renders as a markdown pipe table — its rows do **not** start with
    ``#``. Anchoring the search to a heading line therefore skips printed-TOC
    matches that previously made every TOC entry collide near the front of the
    document.

    Returns -1 when no heading match is found; callers fall back to plain
    ``str.find`` to keep behaviour for documents without rich heading markers.
    """
    cached = _HEADING_PATTERNS_CACHE.get(title)
    if cached is None:
        # ``^#{1,6}\s+`` — heading marker at start of line.
        # ``(?:\*\*|__)?`` — optional bold open.
        # ``(?:[\w.]+\s+)?`` — optional leading numbering like "2.1 ".
        # ``\Q title \E`` (escaped) — the literal title text.
        # ``(?:\*\*|__)?\s*$`` — optional bold close, end of line.
        cached = re.compile(
            r"^#{1,6}[ \t]+(?:\*\*|__)?(?:[\w.]+[ \t]+)?"
            + re.escape(title)
            + r"(?:\*\*|__)?[ \t]*$",
            re.MULTILINE,
        )
        _HEADING_PATTERNS_CACHE[title] = cached
    m = cached.search(full_text, search_from)
    return m.start() if m else -1


class PyMuPDFExtractor:
    """Base extractor for PyMuPDF-supported formats (PDF, MOBI).

    Subclasses only need to apply @register_extractor with the
    appropriate file extension.
    """

    def __init__(self, file_path: str):
        self.file_path = file_path

    def extract_text_by_sections(
        self,
        max_depth: int = 0,
        include_images: bool = True,
        image_dpi: int = 300,
    ) -> List[FileSection]:
        validate_max_depth(max_depth)

        doc = pymupdf.open(self.file_path)
        try:
            md_text = pymupdf4llm.to_markdown(
                doc,
                embed_images=include_images,
                dpi=image_dpi,
                hdr_info=TocHeaders(doc),
            )

            content_blocks = extract_content_blocks(md_text, doc, include_images)

            toc = doc.get_toc()
        finally:
            doc.close()

        if max_depth == 0:
            return create_full_document_section(content_blocks)

        return self._split_by_toc(content_blocks, toc, max_depth)

    def _split_by_toc(
        self,
        blocks: List[ContentBlock],
        toc: list,
        max_depth: int,
    ) -> List[FileSection]:
        """Split content by TOC entries — preserving ImageBlocks within each
        section (audit H3).

        pymupdf4llm doesn't always emit markdown headings for all TOC levels,
        so we search for TOC title text in the cumulative TextBlock content
        and partition the original block list (text + image, in order) at the
        title positions.
        """
        filtered_toc = [(level, title) for level, title, _ in toc if level <= max_depth]
        if not filtered_toc:
            return create_full_document_section(blocks)

        # Build a "virtual cursor" over the block list:
        #  - TextBlocks contribute len(text) + 1 (for the trailing newline we
        #    add when concatenating) to the cumulative position.
        #  - ImageBlocks contribute 0 length but still occupy an index slot.
        # We record (block, range_start, range_end) for every TextBlock so we
        # can slice text on title boundaries.
        full_text = ""
        text_spans: List[tuple[int, int, TextBlock]] = []  # (start, end, block)

        for b in blocks:
            if isinstance(b, TextBlock):
                start = len(full_text)
                full_text += b.text + "\n"
                end = len(full_text)
                text_spans.append((start, end, b))

        # Find positions of each TOC title in full_text.
        #
        # Real-world books print a Table of Contents at the front of the document.
        # The chapter titles appear there as table-cell text **before** they
        # appear at the actual chapter headings. A naive ``full_text.find(title)``
        # picks up the printed-TOC positions and packs every title near the
        # start of the document, leaving the entire body in the last section.
        # We prefer a heading-anchored regex match and fall back to plain
        # ``find`` only when the document doesn't carry markdown heading markers.
        title_positions: List[tuple[int, int, str]] = []
        cursor = 0
        for level, title in filtered_toc:
            # 1. Heading match after the previous match — natural document order.
            pos = _heading_position(full_text, title, search_from=cursor)
            # 2. Heading match anywhere — handles TOC entries that don't appear
            #    in document order (rare but possible).
            if pos < 0:
                pos = _heading_position(full_text, title, search_from=0)
            # 3. Plain text fallback — preserves behaviour for synthetic test
            #    PDFs and any document where pymupdf4llm doesn't decorate the
            #    chapter heading.
            if pos < 0:
                pos = full_text.find(title, cursor)
            if pos < 0:
                pos = full_text.find(title)
            if pos >= 0:
                title_positions.append((pos, level, title))
                cursor = pos + len(title)

        if not title_positions:
            return create_full_document_section(blocks)

        title_positions.sort(key=lambda x: x[0])

        sections: List[FileSection] = []
        for i, (pos, level, title) in enumerate(title_positions):
            # Content starts after the title's line.
            title_end = full_text.find("\n", pos)
            if title_end < 0:
                title_end = pos + len(title)
            content_start = title_end + 1

            content_end = (
                title_positions[i + 1][0]
                if i + 1 < len(title_positions)
                else len(full_text)
            )

            section_blocks = self._slice_blocks(
                blocks, text_spans, content_start, content_end
            )
            sections.append(
                FileSection(level=level, title=title, content=section_blocks)
            )

        return sections if sections else create_full_document_section(blocks)

    @staticmethod
    def _slice_blocks(
        blocks: List[ContentBlock],
        text_spans: List[tuple],
        start: int,
        end: int,
    ) -> List[ContentBlock]:
        """Build a section's content blocks for the text range ``[start, end)``.

        TextBlocks whose span overlaps the range contribute the overlapping
        substring (so a TextBlock straddling a title boundary is sliced).
        ImageBlocks are placed in the section that follows the most recent
        TextBlock contributing to the section. (When no TextBlocks fall in the
        range, all images that appear between adjacent title boundaries — i.e.
        immediately following a TextBlock that closes before ``start`` and
        before any TextBlock that opens at or after ``end`` — are included.)
        """
        # Build (block_index, span) for TextBlocks; for ImageBlocks the span
        # is None — they're positioned by their order in `blocks`.
        out: List[ContentBlock] = []

        # First pass: figure out which TextBlocks contribute, and slice them.
        # Track the position of those TextBlocks in the original `blocks` list
        # so we can interleave nearby ImageBlocks.
        text_span_by_id: dict[int, tuple[int, int]] = {
            id(span_block): (s, e) for s, e, span_block in text_spans
        }

        for block in blocks:
            if isinstance(block, TextBlock):
                span = text_span_by_id.get(id(block))
                if span is None:
                    continue
                s, e = span
                # Intersect [s, e) with [start, end).
                lo = max(s, start)
                hi = min(e, end)
                if lo >= hi:
                    continue
                # Slice the text portion that falls in the section.
                text_lo = lo - s
                # The trailing "\n" we appended is one character past the
                # block's actual text length; clamp the upper bound.
                text_hi = min(hi - s, len(block.text))
                if text_lo < text_hi:
                    sliced = block.text[text_lo:text_hi].strip()
                    if sliced:
                        out.append(TextBlock(text=sliced))
            elif isinstance(block, ImageBlock):
                # Place the image in the section that contains the END of the
                # TextBlock immediately preceding it. Visually the image
                # "closes" that TextBlock, so it belongs in whatever section
                # the TextBlock's last character falls into. Using the START of
                # the preceding TextBlock (a previous implementation) silently
                # dropped any image whose preceding TextBlock began outside the
                # current section's range — e.g. when the preceding TextBlock
                # also contained the section's heading line, its `s` was less
                # than `content_start` and the image fell out.
                idx = blocks.index(block)
                most_recent_text: TextBlock | None = None
                for j in range(idx - 1, -1, -1):
                    if isinstance(blocks[j], TextBlock):
                        most_recent_text = blocks[j]  # type: ignore[assignment]
                        break
                if most_recent_text is None:
                    # No preceding TextBlock — image belongs to whichever section
                    # starts at offset 0.
                    if start == 0:
                        out.append(block)
                    continue
                span = text_span_by_id.get(id(most_recent_text))
                if span is None:
                    continue
                s, e = span
                # `e` is the exclusive end of the span (s + len(text) + 1 for
                # the appended newline). The TextBlock's last actual character
                # is at offset e - 2 — that's the position we attribute to the
                # following image.
                last_char_pos = max(s, e - 2)
                if start <= last_char_pos < end:
                    out.append(block)

        return out

    def get_metadata(self) -> Metadata:
        doc = pymupdf.open(self.file_path)
        try:
            metadata = doc.metadata
        finally:
            doc.close()

        return Metadata(
            title=metadata.get("title") or None,
            author=metadata.get("author") or None,
        )
