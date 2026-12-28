"""DOCX belgelerini belge sırasını ve başlık hiyerarşisini koruyarak ayrıştıran modül."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from docx import Document
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph


_HEADING_STYLE_RE = re.compile(r"^Heading\s+(\d+)$", re.IGNORECASE)
_NUMBERED_HEADING_RE = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+\S")
_CAPTION_RE = re.compile(r"^(Şekil|Tablo|Figure|Table)\s+\d+\s*[:.\-]", re.IGNORECASE)


def _clean_text(text: str) -> str:
    """Satır içi gereksiz boşluk ve kırılmaları temizler."""
    text = re.sub(r"(?<!\s)/\s*\n\s*", "/", text)
    text = re.sub(r"\s*\n\s*", " ", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def _detect_heading_level(paragraph: Paragraph, text: str) -> int | None:
    """Paragrafın başlık seviyesini tespit eder (başlık değilse None)."""
    style_name = (paragraph.style.name or "").strip() if paragraph.style else ""

    # 1. Standart Word başlık stilleri (Heading 1, Heading 2, Title vb.)
    if style_name.lower() == "title":
        return 1
    match = _HEADING_STYLE_RE.match(style_name)
    if match:
        return int(match.group(1))

    # 2. Normal stilde ama tamamı kalın yazılmış başlıklar (ör. 13 pt -> L1, 10.5 pt -> L2)
    runs = [r for r in paragraph.runs if r.text.strip()]
    if not runs or not all(bool(r.bold) for r in runs):
        return None

    # Çok uzun veya nokta/iki nokta ile biten tam cümleleri başlık sayma
    if len(text) > 160 or text.endswith((".", ":")):
        return None

    # Numaralı başlık varsa derinliği numaradan belirle (1. -> 1, 2.1. -> 2, 2.1.3 -> 3)
    num_match = _NUMBERED_HEADING_RE.match(text)
    if num_match:
        return num_match.group(1).count(".") + 1

    # Numarasız ama tamamı kalın + büyük puntolu başlıklar
    sizes = [r.font.size.pt for r in runs if r.font.size is not None]
    if sizes:
        max_size = max(sizes)
        if max_size >= 12.5:
            return 1
        if max_size >= 10.5:
            return 2

    return None


def _is_caption(paragraph: Paragraph, text: str) -> bool:
    """Paragrafın şekil/tablo açıklaması olup olmadığını kontrol eder."""
    style_name = (paragraph.style.name or "").lower() if paragraph.style else ""
    if "caption" in style_name:
        return True
    if _CAPTION_RE.match(text):
        runs = [r for r in paragraph.runs if r.text.strip()]
        sizes = [r.font.size.pt for r in runs if r.font.size is not None]
        if not sizes or max(sizes) <= 9.5:
            return True
    return False


def _extract_table(table: Table) -> tuple[list[list[str]], str]:
    """Tabloyu temizlenmiş satır listesine ve metin gösterimine dönüştürür."""
    rows: list[list[str]] = []
    for row in table.rows:
        cells: list[str] = []
        prev_tc = None
        for cell in row.cells:
            # Yatay birleştirilmiş (merged) hücrelerin tekrarını önle
            if cell._tc is prev_tc:
                continue
            prev_tc = cell._tc
            cells.append(_clean_text(cell.text))

        if any(cells):
            rows.append(cells)

    text_lines = [" | ".join(c for c in r if c) for r in rows]
    return rows, "\n".join(line for line in text_lines if line)


def parse_docx(path: str | Path) -> list[dict[str, Any]]:
    """DOCX belgesini belge sırasını koruyarak blok listesine dönüştürür.

    Dönen her blok şu alanları içerir:
      - type: "heading" | "paragraph" | "list_item" | "caption" | "table"
      - text: Temizlenmiş metin
      - section_path: Blok anındaki aktif başlık hiyerarşisi (list[str])
      - level: (yalnızca heading için) başlık seviyesi (int)
      - rows: (yalnızca table için) hücre matrisi (list[list[str]])
    """
    doc = Document(Path(path))
    blocks: list[dict[str, Any]] = []
    heading_stack: list[tuple[int, str]] = []

    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            paragraph = Paragraph(child, doc)
            text = _clean_text(paragraph.text)
            if not text:
                continue

            level = _detect_heading_level(paragraph, text)
            if level is not None:
                while heading_stack and heading_stack[-1][0] >= level:
                    heading_stack.pop()
                heading_stack.append((level, text))
                blocks.append(
                    {
                        "type": "heading",
                        "level": level,
                        "text": text,
                        "section_path": [h[1] for h in heading_stack],
                    }
                )
                continue

            section_path = [h[1] for h in heading_stack]
            style_name = (paragraph.style.name or "") if paragraph.style else ""

            if _is_caption(paragraph, text):
                block_type = "caption"
            elif style_name.lower().startswith("list"):
                block_type = "list_item"
            else:
                block_type = "paragraph"

            blocks.append(
                {
                    "type": block_type,
                    "text": text,
                    "section_path": section_path,
                }
            )

        elif isinstance(child, CT_Tbl):
            table = Table(child, doc)
            rows, table_text = _extract_table(table)
            if not table_text:
                continue
            blocks.append(
                {
                    "type": "table",
                    "rows": rows,
                    "text": table_text,
                    "section_path": [h[1] for h in heading_stack],
                }
            )

    return blocks


def blocks_to_text(blocks: list[dict[str, Any]]) -> str:
    """Parser bloklarını okunabilir tek bir metne birleştirir."""
    parts: list[str] = []
    for block in blocks:
        if block["type"] == "list_item":
            parts.append(f"- {block['text']}")
        else:
            parts.append(block["text"])
    return "\n\n".join(parts)


if __name__ == "__main__":
    import json
    import os
    import sys

    from dotenv import load_dotenv

    load_dotenv()

    args = [a for a in sys.argv[1:] if a != "--json"]
    as_json = "--json" in sys.argv[1:]
    doc_path = Path(args[0]) if args else Path(os.getenv("SAMPLE_DOCX_PATH", "data/sample.docx"))

    parsed = parse_docx(doc_path)

    if as_json:
        print(json.dumps(parsed, ensure_ascii=False, indent=2))
    else:
        print(f"Belge: {doc_path} | Toplam blok: {len(parsed)}\n")
        for i, b in enumerate(parsed):
            lvl = f" (L{b['level']})" if b["type"] == "heading" else ""
            sec = " > ".join(b["section_path"]) if b["section_path"] else "Kapak / Üst Bilgi"
            print(f"[{i:02d}] {b['type'].upper()}{lvl} | Bölüm: {sec}")
            print(b["text"])
            print("-" * 60)

