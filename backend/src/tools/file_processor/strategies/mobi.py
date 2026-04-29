"""MOBI extractor using PyMuPDF."""

from tools.file_processor.decorators import register_extractor
from tools.file_processor.strategies._pymupdf_base import PyMuPDFExtractor


@register_extractor(".mobi")
class MobiExtractor(PyMuPDFExtractor):
    pass
