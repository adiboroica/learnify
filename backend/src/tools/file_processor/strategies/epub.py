"""EPUB extractor using ebooklib for native EPUB parsing."""

import base64
import posixpath
import re
from html.parser import HTMLParser
from typing import List, Dict
from urllib.parse import unquote, urldefrag

from ebooklib import epub, ITEM_DOCUMENT, ITEM_IMAGE

from tools.file_processor.models import FileSection, TextBlock, ImageBlock, ContentBlock, Metadata
from tools.file_processor.decorators import register_extractor
from tools.file_processor.utils import validate_max_depth, create_full_document_section


IGNORED_CONTENT_TAGS = {"head", "style", "script"}
HEADING_TAGS = ("h1", "h2", "h3", "h4", "h5", "h6")


class EpubContentParser(HTMLParser):
    """Parse XHTML/HTML to extract text and image references in document order."""

    def __init__(self, image_map: Dict[str, str], include_images: bool = True):
        super().__init__()
        self.image_map = image_map
        self.include_images = include_images
        self.blocks: List[ContentBlock] = []
        self.current_text: List[str] = []
        self.in_heading = False
        self.current_heading_level = 0
        self.headings: List[tuple] = []
        self.anchors: Dict[str, int] = {}
        self.ignored_content_depth = 0

    def handle_starttag(self, tag: str, attrs: list):
        tag = tag.lower()
        attrs_dict = {name.lower(): value for name, value in attrs}

        if self.ignored_content_depth:
            if tag in IGNORED_CONTENT_TAGS:
                self.ignored_content_depth += 1
            return

        if tag in IGNORED_CONTENT_TAGS:
            self._flush_text()
            self.ignored_content_depth = 1
            return

        anchor = attrs_dict.get("id") or attrs_dict.get("name")
        if anchor:
            if self.current_text:
                self._flush_text()
            self.anchors[anchor] = len(self.blocks)

        if tag in HEADING_TAGS:
            self._flush_text()
            self.in_heading = True
            self.current_heading_level = int(tag[1])

        if tag == "img" and self.include_images:
            self._flush_text()
            src = attrs_dict.get("src", "")
            image_data = self._find_image(src)
            if image_data:
                self.blocks.append(ImageBlock(image_url=image_data))

    def handle_endtag(self, tag: str):
        tag = tag.lower()

        if self.ignored_content_depth:
            if tag in IGNORED_CONTENT_TAGS:
                self.ignored_content_depth -= 1
            return

        if tag in HEADING_TAGS:
            self.in_heading = False
            self.current_heading_level = 0

    def handle_data(self, data: str):
        if self.ignored_content_depth:
            return

        text = data.strip()
        if text:
            self.current_text.append(text)
            if self.in_heading and self.current_heading_level > 0:
                self.headings.append(
                    (self.current_heading_level, text, len(self.blocks))
                )

    def _flush_text(self):
        if self.current_text:
            combined = " ".join(self.current_text)
            if combined.strip():
                self.blocks.append(TextBlock(text=combined))
            self.current_text = []

    def _find_image(self, src: str) -> str | None:
        """Find image in map using various path normalizations."""
        if not src:
            return None

        if src in self.image_map:
            return self.image_map[src]

        filename = src.split("/")[-1]
        if filename in self.image_map:
            return self.image_map[filename]

        normalized = re.sub(r"^(\.\./)+", "", src)
        if normalized in self.image_map:
            return self.image_map[normalized]

        parts = src.split("/")
        for i in range(len(parts)):
            partial = "/".join(parts[i:])
            if partial in self.image_map:
                return self.image_map[partial]

        for key, value in self.image_map.items():
            if key.endswith("/" + filename) or key == filename:
                return value
            if src.endswith(key) or key.endswith(src):
                return value

        return None

    def get_blocks(self) -> List[ContentBlock]:
        self._flush_text()
        return self.blocks


def _normalize_href(href: str) -> tuple[str, str]:
    path, fragment = urldefrag(unquote(href))
    normalized = posixpath.normpath(path)
    return ("" if normalized == "." else normalized), fragment


@register_extractor(".epub")
class EpubExtractor:
    """Extractor for EPUB files using native ebooklib parsing."""

    def __init__(self, file_path: str):
        self.file_path = file_path

    def extract_text_by_sections(
        self,
        max_depth: int = 0,
        include_images: bool = True,
        image_dpi: int = 300,  # Unused: EPUB images are pre-rendered
    ) -> List[FileSection]:
        validate_max_depth(max_depth)

        book = epub.read_epub(self.file_path)

        image_map = self._build_image_map(book) if include_images else {}

        all_blocks: List[ContentBlock] = []
        all_headings: List[tuple] = []
        item_starts: Dict[str, int] = {}
        anchor_starts: Dict[tuple[str, str], int] = {}

        for item in self._iter_spine_documents(book):
            filename = item.file_name.lower()
            if "nav" in filename or "toc" in filename:
                continue

            normalized_name = posixpath.normpath(item.file_name)
            item_starts[normalized_name] = len(all_blocks)

            parser = EpubContentParser(image_map, include_images)
            content = item.content.decode("utf-8", errors="ignore")
            parser.feed(content)

            block_offset = len(all_blocks)
            for level, title, idx in parser.headings:
                all_headings.append((level, title, idx + block_offset))
            for anchor, idx in parser.anchors.items():
                anchor_starts[(normalized_name, anchor)] = idx + block_offset

            all_blocks.extend(parser.get_blocks())

        if max_depth == 0:
            return create_full_document_section(all_blocks)

        toc_entries = self._toc_entries(book)
        if toc_entries:
            return self._split_by_toc(
                all_blocks,
                toc_entries,
                item_starts,
                anchor_starts,
                max_depth,
            )

        if not all_headings:
            return create_full_document_section(all_blocks)

        return self._split_by_headings(all_blocks, all_headings, max_depth)

    def _iter_spine_documents(self, book: epub.EpubBook):
        """Yield document items in spine order, falling back to item order."""
        documents = {
            item.id: item
            for item in book.get_items_of_type(ITEM_DOCUMENT)
            if getattr(item, "id", None)
        }

        yielded: set[str] = set()
        for spine_entry in book.spine:
            item_id = spine_entry[0] if isinstance(spine_entry, tuple) else spine_entry
            item = documents.get(item_id)
            if item is None:
                continue
            yielded.add(item_id)
            yield item

        if yielded:
            return

        yield from book.get_items_of_type(ITEM_DOCUMENT)

    def _toc_entries(self, book: epub.EpubBook) -> List[tuple[int, str, str]]:
        """Return flattened EPUB TOC entries as (level, title, href)."""
        entries: List[tuple[int, str, str]] = []

        def walk(items, level: int = 1) -> None:
            for item in items:
                if isinstance(item, tuple):
                    toc_item, children = item
                    add_entry(toc_item, level)
                    walk(children, level + 1)
                    continue

                add_entry(item, level)

        def add_entry(item, level: int) -> None:
            title = " ".join((getattr(item, "title", "") or "").split())
            href = getattr(item, "href", "") or ""
            if title and href:
                entries.append((level, title, href))

        walk(book.toc)
        return entries

    def _build_image_map(self, book: epub.EpubBook) -> Dict[str, str]:
        """Build a map of image paths to base64 data URLs."""
        image_map = {}

        for item in book.get_items_of_type(ITEM_IMAGE):
            mime = item.media_type
            data = base64.b64encode(item.content).decode("utf-8")
            data_url = f"data:{mime};base64,{data}"

            full_name = item.file_name
            filename = full_name.split("/")[-1]

            image_map[full_name] = data_url
            image_map[filename] = data_url

            parts = full_name.split("/")
            for i in range(len(parts)):
                partial = "/".join(parts[i:])
                image_map[partial] = data_url

        return image_map

    def _split_by_headings(
        self,
        blocks: List[ContentBlock],
        headings: List[tuple],
        max_depth: int,
    ) -> List[FileSection]:
        """Split content blocks into sections based on headings."""
        filtered_headings = [
            (level, title, idx) for level, title, idx in headings if level <= max_depth
        ]

        if not filtered_headings:
            return create_full_document_section(blocks)

        sections: List[FileSection] = []

        for i, (level, title, start_idx) in enumerate(filtered_headings):
            if i + 1 < len(filtered_headings):
                end_idx = filtered_headings[i + 1][2]
            else:
                end_idx = len(blocks)

            section_blocks = blocks[start_idx:end_idx]
            if i == 0:
                section_blocks = (
                    self._frontmatter_images(blocks, start_idx) + section_blocks
                )
            sections.append(
                FileSection(level=level, title=title, content=section_blocks)
            )

        return sections if sections else create_full_document_section(blocks)

    def _split_by_toc(
        self,
        blocks: List[ContentBlock],
        toc_entries: List[tuple[int, str, str]],
        item_starts: Dict[str, int],
        anchor_starts: Dict[tuple[str, str], int],
        max_depth: int,
    ) -> List[FileSection]:
        """Split content blocks using EPUB TOC targets and spine positions."""
        boundaries: List[tuple[int, int, int, str]] = []

        for order, (level, title, href) in enumerate(toc_entries):
            if level > max_depth:
                continue

            start_idx = self._resolve_toc_start(
                href,
                item_starts,
                anchor_starts,
            )
            if start_idx is None:
                continue

            boundaries.append((start_idx, order, level, title))

        if not boundaries:
            return create_full_document_section(blocks)

        boundaries.sort(key=lambda entry: (entry[0], entry[1]))

        sections: List[FileSection] = []
        for i, (start_idx, _, level, title) in enumerate(boundaries):
            if i + 1 < len(boundaries):
                end_idx = boundaries[i + 1][0]
            else:
                end_idx = len(blocks)

            section_blocks = blocks[start_idx:end_idx]
            if i == 0:
                section_blocks = (
                    self._frontmatter_images(blocks, start_idx) + section_blocks
                )
            sections.append(
                FileSection(
                    level=level,
                    title=title,
                    content=section_blocks,
                )
            )

        return sections if sections else create_full_document_section(blocks)

    @staticmethod
    def _frontmatter_images(
        blocks: List[ContentBlock],
        first_start_idx: int,
    ) -> List[ContentBlock]:
        """Keep pre-TOC images without assigning frontmatter text to a chapter."""
        if first_start_idx <= 0:
            return []
        return [
            block
            for block in blocks[:first_start_idx]
            if isinstance(block, ImageBlock)
        ]

    def _resolve_toc_start(
        self,
        href: str,
        item_starts: Dict[str, int],
        anchor_starts: Dict[tuple[str, str], int],
    ) -> int | None:
        """Resolve a TOC href to a content-block index."""
        path, fragment = _normalize_href(href)
        resolved_path = self._resolve_item_path(path, item_starts)
        if resolved_path is None:
            return None

        if fragment:
            anchor_start = anchor_starts.get((resolved_path, fragment))
            if anchor_start is not None:
                return anchor_start

        return item_starts.get(resolved_path)

    @staticmethod
    def _resolve_item_path(path: str, item_starts: Dict[str, int]) -> str | None:
        """Resolve exact or unique-suffix TOC paths against spine item paths."""
        if not path:
            return None

        if path in item_starts:
            return path

        stripped = path.lstrip("./")
        if stripped in item_starts:
            return stripped

        matches = [
            item_path
            for item_path in item_starts
            if item_path == stripped or item_path.endswith(f"/{stripped}")
        ]
        return matches[0] if len(matches) == 1 else None

    def get_metadata(self) -> Metadata:
        book = epub.read_epub(self.file_path)

        title = book.get_metadata("DC", "title")
        author = book.get_metadata("DC", "creator")

        return Metadata(
            title=title[0][0] if title else None,
            author=author[0][0] if author else None,
        )
