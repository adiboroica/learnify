"""Base class for PyMuPDF-based extractors (PDF, MOBI).

Uses pymupdf4llm for rich markdown formatting and page-level TOC anchors
to restore correct text/image ordering.
"""

from collections import defaultdict
from dataclasses import dataclass
import re
from typing import Any, List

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
_HEADING_BOX_CLASSES = {"page-header", "section-header"}
_HEADING_MERGE_GAP = 8


@dataclass(frozen=True)
class _PageMarkdown:
    number: int
    text: str
    start: int
    end: int
    boxes: list[dict[str, Any]]


@dataclass(frozen=True)
class _HeadingRun:
    index: int
    start: int
    end: int
    text: str
    classes: frozenset[str]


@dataclass(frozen=True)
class _TocBoundary:
    order: int
    page_number: int
    heading_start: int
    content_start: int
    level: int
    title: str
    matched: bool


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
            page_chunks = pymupdf4llm.to_markdown(
                doc,
                embed_images=include_images,
                dpi=image_dpi,
                hdr_info=TocHeaders(doc),
                page_chunks=True,
            )
            md_text, pages = self._page_chunks_to_markdown(page_chunks)
            toc = doc.get_toc()

            content_blocks = extract_content_blocks(md_text, doc, include_images)

            if max_depth == 0:
                return create_full_document_section(content_blocks)

            sections = self._split_page_chunks_by_toc(
                md_text,
                pages,
                toc,
                max_depth,
                doc,
                include_images,
            )
            if sections:
                return sections

            return create_full_document_section(content_blocks)
        finally:
            doc.close()

    @staticmethod
    def _page_chunks_to_markdown(page_chunks: Any) -> tuple[str, list[_PageMarkdown]]:
        """Flatten pymupdf4llm page chunks while preserving page offsets."""
        if not isinstance(page_chunks, list):
            text = str(page_chunks or "")
            return text, [_PageMarkdown(1, text, 0, len(text), [])] if text else []

        parts: list[str] = []
        pages: list[_PageMarkdown] = []
        cursor = 0

        for index, chunk in enumerate(page_chunks, 1):
            if not isinstance(chunk, dict):
                text = str(chunk or "")
                metadata: dict[str, Any] = {}
                boxes: list[dict[str, Any]] = []
            else:
                text = str(chunk.get("text") or "")
                metadata = chunk.get("metadata") or {}
                boxes = list(chunk.get("page_boxes") or [])

            page_number = int(metadata.get("page_number") or index)
            start = cursor
            parts.append(text)
            cursor += len(text)
            end = cursor

            # Keep page boundaries visible to markdown consumers without
            # changing page-local box positions.
            parts.append("\n\n")
            cursor += 2

            pages.append(
                _PageMarkdown(
                    number=page_number,
                    text=text,
                    start=start,
                    end=end,
                    boxes=boxes,
                )
            )

        return "".join(parts), pages

    def _split_page_chunks_by_toc(
        self,
        md_text: str,
        pages: list[_PageMarkdown],
        toc: list,
        max_depth: int,
        doc: pymupdf.Document,
        include_images: bool,
    ) -> List[FileSection]:
        """Split page-chunk markdown using TOC page numbers as anchors.

        The older full-document title search is brittle for books whose
        bookmark titles differ from rendered headings, e.g. a TOC entry
        ``Chapter 4.4: Do It!`` rendered as separate ``CHAPTER 4.4`` and
        ``Do it!`` headings. Page anchors avoid matching printed TOC tables.
        """
        filtered_toc = [
            (level, title, page_num)
            for level, title, page_num in toc
            if level <= max_depth
        ]
        if not filtered_toc:
            return []

        page_by_number = {page.number: page for page in pages}
        used_heading_runs: defaultdict[int, set[int]] = defaultdict(set)

        boundaries: list[_TocBoundary] = []
        for order, (level, title, page_num) in enumerate(filtered_toc):
            page = page_by_number.get(page_num)
            if page is None:
                continue

            run = self._match_heading_run(
                title,
                self._heading_runs(page),
                used_heading_runs[page_num],
            )
            if run is not None:
                used_heading_runs[page_num].add(run.index)
                heading_start = page.start + run.start
                content_start = self._consume_heading_fragments(
                    md_text,
                    page.start + run.end,
                    title,
                    run.text,
                )
            else:
                previous = boundaries[-1] if boundaries else None
                if (
                    previous is not None
                    and previous.page_number == page_num
                    and (previous.matched or previous.content_start > page.start)
                ):
                    heading_start = previous.heading_start
                    content_start = previous.content_start
                else:
                    heading_start = page.start
                    content_start = page.start

            boundaries.append(
                _TocBoundary(
                    order=order,
                    page_number=page_num,
                    heading_start=heading_start,
                    content_start=content_start,
                    level=level,
                    title=title,
                    matched=run is not None,
                )
            )

        if not boundaries:
            return []

        boundaries.sort(key=lambda b: (b.heading_start, b.order))

        sections: List[FileSection] = []
        index = 0
        while index < len(boundaries):
            boundary = boundaries[index]
            content_start = boundary.content_start
            content_end_index = index

            while (
                content_end_index + 1 < len(boundaries)
                and self._is_title_only_same_level_boundary(
                    md_text,
                    boundary,
                    boundaries[content_end_index],
                    boundaries[content_end_index + 1],
                )
            ):
                content_end_index += 1
                if boundaries[content_end_index].matched:
                    content_start = boundaries[content_end_index].content_start

            content_end = (
                boundaries[content_end_index + 1].heading_start
                if content_end_index + 1 < len(boundaries)
                else len(md_text)
            )
            content_start = min(content_start, content_end)
            section_md = md_text[content_start:content_end]
            section_blocks = extract_content_blocks(section_md, doc, include_images)
            if index == 0 and include_images and boundary.heading_start > 0:
                prefix_blocks = [
                    block
                    for block in extract_content_blocks(
                        md_text[: boundary.heading_start],
                        doc,
                        include_images,
                    )
                    if isinstance(block, ImageBlock)
                ]
                if prefix_blocks:
                    section_blocks = prefix_blocks + section_blocks
            sections.append(
                FileSection(
                    level=boundary.level,
                    title=boundary.title,
                    content=section_blocks,
                )
            )
            index = content_end_index + 1

        return sections

    @staticmethod
    def _heading_runs(page: _PageMarkdown) -> list[_HeadingRun]:
        """Group adjacent heading-ish boxes into a single logical heading."""
        runs: list[_HeadingRun] = []
        current_start: int | None = None
        current_end = 0
        current_classes: set[str] = set()

        def flush() -> None:
            nonlocal current_start, current_end, current_classes
            if current_start is None:
                return
            text = page.text[current_start:current_end]
            runs.append(
                _HeadingRun(
                    index=len(runs),
                    start=current_start,
                    end=current_end,
                    text=text,
                    classes=frozenset(current_classes),
                )
            )
            current_start = None
            current_end = 0
            current_classes = set()

        for box in sorted(page.boxes, key=lambda b: (b.get("pos") or (0, 0))[0]):
            box_class = str(box.get("class") or "")
            pos = box.get("pos") or (0, 0)
            start, end = int(pos[0]), int(pos[1])

            if box_class in _HEADING_BOX_CLASSES:
                if (
                    current_start is not None
                    and start <= current_end + _HEADING_MERGE_GAP
                ):
                    current_end = max(current_end, end)
                else:
                    flush()
                    current_start = start
                    current_end = end
                current_classes.add(box_class)
                continue

            if end > start:
                flush()

        flush()
        return runs

    @classmethod
    def _match_heading_run(
        cls,
        title: str,
        runs: list[_HeadingRun],
        used: set[int],
    ) -> _HeadingRun | None:
        """Find the best heading run for a TOC title on the same page."""
        candidates = [run for run in runs if run.index not in used]
        if not candidates:
            return None

        variants = cls._title_variants(title)
        scored = [
            (cls._heading_match_score(variants, run.text), run)
            for run in candidates
        ]
        best_score, best_run = max(scored, key=lambda item: item[0])
        if best_score > 0:
            return best_run

        # Last-resort same-page order fallback. Prefer real section headers
        # over page headers when pymupdf4llm could not match text cleanly.
        for run in candidates:
            if "section-header" in run.classes:
                return run
        return candidates[0]

    @classmethod
    def _is_title_only_same_level_boundary(
        cls,
        md_text: str,
        section_boundary: _TocBoundary,
        current: _TocBoundary,
        next_boundary: _TocBoundary,
    ) -> bool:
        """Return true for same-page title/subtitle TOC siblings.

        Some PDFs expose a chapter title and subtitle as same-level bookmarks
        on the same page. If no visible content exists between their matched
        headings, the first bookmark is a title wrapper rather than an empty
        section; use the next boundary's content start for the first title and
        suppress the subtitle sibling.
        """
        if (
            current.level != next_boundary.level
            or current.page_number != next_boundary.page_number
        ):
            return False

        if (
            not next_boundary.matched
            and next_boundary.heading_start <= section_boundary.heading_start
        ):
            return True

        if current.content_start > next_boundary.heading_start:
            return False

        between = md_text[current.content_start : next_boundary.heading_start]
        return not cls._has_visible_markdown_content(between)

    @staticmethod
    def _has_visible_markdown_content(markdown: str) -> bool:
        markdown = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", markdown)
        return bool(markdown.strip())

    @classmethod
    def _consume_heading_fragments(
        cls,
        page_text: str,
        start: int,
        title: str,
        matched_text: str,
    ) -> int:
        """Consume untagged markdown heading lines that complete a TOC title.

        Some real PDFs render a long bookmark title across two visual heading
        lines, but pymupdf4llm tags only the first line as a section-header
        page box. The second line still appears as a markdown heading in
        ``page_text``. If adding that next heading line improves the title
        match, treat it as part of the heading and start section content after
        it.
        """
        variants = cls._title_variants(title)
        consumed_end = start
        combined = matched_text
        score = cls._heading_match_score(variants, combined)

        while consumed_end < len(page_text):
            match = re.match(
                r"[ \t\r\n]*(#{1,6}[ \t]+[^\n]*)(?:\n|$)",
                page_text[consumed_end:],
            )
            if not match:
                break

            candidate_line = match.group(1)
            candidate_text = f"{combined}\n{candidate_line}"
            candidate_score = cls._heading_match_score(variants, candidate_text)
            if candidate_score <= score:
                break

            combined = candidate_text
            score = candidate_score
            consumed_end += match.end()

        return consumed_end

    @classmethod
    def _title_variants(cls, title: str) -> list[str]:
        raw_variants = [title]
        if ":" in title:
            before, after = title.split(":", 1)
            raw_variants.extend([f"{before} {after}", before, after])

        variants: list[str] = []
        for variant in raw_variants:
            normalized = cls._normalized_heading_text(variant)
            if normalized and normalized not in variants:
                variants.append(normalized)
        return variants

    @classmethod
    def _heading_match_score(cls, title_variants: list[str], run_text: str) -> int:
        run = cls._normalized_heading_text(run_text)
        if not run:
            return 0

        for index, variant in enumerate(title_variants):
            if not variant:
                continue
            if run == variant:
                return 100 - index
            if cls._contains_phrase(run, variant):
                return 90 - index
            if cls._contains_phrase(variant, run):
                return 80 - index
        return 0

    @staticmethod
    def _contains_phrase(haystack: str, needle: str) -> bool:
        return bool(needle and f" {needle} " in f" {haystack} ")

    @staticmethod
    def _normalized_heading_text(text: str) -> str:
        text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
        text = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", text)
        text = re.sub(r"[\*_`#\[\]\(\)]", " ", text)
        text = text.casefold()
        text = re.sub(r"[^\w]+", " ", text)
        return " ".join(text.split())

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
