"""EPUB extractor using ebooklib for native EPUB parsing."""

import base64
import re
from html.parser import HTMLParser
from typing import List, Dict

from ebooklib import epub, ITEM_DOCUMENT, ITEM_IMAGE

from tools.file_processor.models import FileSection, TextBlock, ImageBlock, ContentBlock, Metadata
from tools.file_processor.decorators import register_extractor
from tools.file_processor.utils import validate_max_depth, create_full_document_section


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

    def handle_starttag(self, tag: str, attrs: list):
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._flush_text()
            self.in_heading = True
            self.current_heading_level = int(tag[1])

        if tag == "img" and self.include_images:
            self._flush_text()
            attrs_dict = dict(attrs)
            src = attrs_dict.get("src", "")
            image_data = self._find_image(src)
            if image_data:
                self.blocks.append(ImageBlock(image_url=image_data))

    def handle_endtag(self, tag: str):
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.in_heading = False
            self.current_heading_level = 0

    def handle_data(self, data: str):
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

        for item in book.get_items_of_type(ITEM_DOCUMENT):
            filename = item.file_name.lower()
            if "nav" in filename or "toc" in filename:
                continue

            parser = EpubContentParser(image_map, include_images)
            content = item.content.decode("utf-8", errors="ignore")
            parser.feed(content)

            block_offset = len(all_blocks)
            for level, title, idx in parser.headings:
                all_headings.append((level, title, idx + block_offset))

            all_blocks.extend(parser.get_blocks())

        if max_depth == 0 or not all_headings:
            return create_full_document_section(all_blocks)

        return self._split_by_headings(all_blocks, all_headings, max_depth)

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
            sections.append(
                FileSection(level=level, title=title, content=section_blocks)
            )

        return sections if sections else create_full_document_section(blocks)

    def get_metadata(self) -> Metadata:
        book = epub.read_epub(self.file_path)

        title = book.get_metadata("DC", "title")
        author = book.get_metadata("DC", "creator")

        return Metadata(
            title=title[0][0] if title else None,
            author=author[0][0] if author else None,
        )
