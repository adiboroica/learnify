"""Protocol defining the interface for file extractors."""

from typing import List, Protocol, runtime_checkable

from tools.file_processor.models import FileSection, Metadata


@runtime_checkable
class FileExtractor(Protocol):
    """Interface for file extractors."""

    file_path: str

    def extract_text_by_sections(
        self,
        max_depth: int = 0,
        include_images: bool = True,
        image_dpi: int = 300,
    ) -> List[FileSection]:
        """Extract text from the file and split into sections."""
        ...

    def get_metadata(self) -> Metadata:
        """Extract document metadata."""
        ...
