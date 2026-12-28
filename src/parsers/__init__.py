from pathlib import Path
from typing import Any

from .docx_parser import blocks_to_text, parse_docx
from .pdf_parser import parse_pdf

SUPPORTED_EXTENSIONS = {".docx", ".pdf"}


def parse_document(path: str | Path) -> list[dict[str, Any]]:
  """Dosya uzantısına göre uygun parser'ı (DOCX veya PDF) çağırır."""

  ext = Path(path).suffix.lower()

  if ext == ".docx":
    return parse_docx(path)

  if ext == ".pdf":
    return parse_pdf(path)

  raise ValueError(f"Desteklenmeyen dosya türü: {ext} (desteklenenler: {SUPPORTED_EXTENSIONS} )")

__all__ = [
    "SUPPORTED_EXTENSIONS",
    "blocks_to_text",
    "parse_document",
    "parse_docx",
    "parse_pdf"
]
