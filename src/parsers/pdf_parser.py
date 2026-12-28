"""PDF belgelerini pymupdf4llm ile başlık, tablo ve liste yapısını koruyarak ayrıştıran modül."""

from __future__ import annotations
import re
from pathlib import Path
from typing import Any

import pymupdf4llm

_MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_MD_LIST_RE = re.compile(r"^(?:[-*•]|\d+[.)])\s+(.+?)\s*$")
_MD_TABLE_SEP_RE = re.compile(r"^\|?[\s:\-|]+\|?$")
_PAGE_SEP_RE = re.compile(r"^-{3,}$")


def _clean_inline_markdown(text: str) -> str:
  """Kalın/italik/kod işaretlerini sadeleştirir ve fazla boşlukları temizler."""

  text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
  text = re.sub(r"__(.+?)__", r"\1", text)
  text = re.sub(r"`(.+?)`", r"\1", text)
  text = re.sub(r"[ \t]{2,}", " " ,text)
  text = re.sub(r"(?<!\w)_(.+?)_(?!\w)", r"\1", text)
  text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)

  return text.strip()


def _parse_md_table(table_lines: list[str]) -> tuple[list[list[str]], str]:
  """Markdown tablo satırlarını hücre matrisi ve temiz metne çevirir."""
  
  rows: list[list[str]] = []

  for line in table_lines:
    stripped = line.strip()
    if _MD_TABLE_SEP_RE.match(stripped) and "-" in stripped:
      continue
      
    cells = [_clean_inline_markdown(c) for c in stripped.strip("|").split("|")]

    if any(cells):
      rows.append(cells)
  
  text_lines = [" | ".join(c for c in r if c) for r in rows]

  return rows, "\n".join(line for line in text_lines if line)


def parse_pdf(path: str | Path) -> list[dict[str, Any]]:
  """PDF belgesini parse_docx() ile aynı şemada blok listesine dönüştürür."""

  pdf_path = Path(path)

  if not pdf_path.exists():
    raise FileNotFoundError(f"PDF dosyası bulunamadı: {pdf_path}")

  md_text: str = pymupdf4llm.to_markdown(str(pdf_path))
  lines = md_text.splitlines()

  blocks: list[dict[str, Any]] = []
  heading_stack: list[tuple[int, str]] = []
  para_buf: list[str] = []
  table_buf: list[str] = []

  def flush_paragraph() -> None:
    
    nonlocal para_buf

    if not para_buf:
      return
    
    text = _clean_inline_markdown(" ".join(para_buf))
    para_buf = []

    if text:
      blocks.append(
        {
          "type": "paragraph",
          "text": text,
          "section_path": [h[1] for h in heading_stack]
        }
      )


  def flush_table() -> None:
    
    nonlocal table_buf

    if not table_buf:
      return
    
    rows, table_text = _parse_md_table(table_buf)
    table_buf = []

    if table_text:
      blocks.append(
        {
          "type": "table",
          "rows": rows,
          "text": table_text,
          "section_path": [h[1] for h in heading_stack]
        }
      )


  for raw_line in lines:
    line = raw_line.strip()

    # Boş satır veya sayfa ayırıcı (-----) -> açık tamponları kapat
    if not line or _PAGE_SEP_RE.match(line):
      flush_paragraph()
      flush_table()
      continue
      
    plain_line = _clean_inline_markdown(line)
    if plain_line.isdigit() and len(plain_line) <= 4:
      continue
    
    # Markdown tablo satırı (| col1 | col2 |)
    if line.startswith("|") and line.endswith("|") and line.count("|") >= 2:
      flush_paragraph()
      table_buf.append(line)
      continue

    flush_table()

    # Markdown başlık (#, ##, ###)
    h_match = _MD_HEADING_RE.match(line)

    if h_match:
      flush_paragraph()
      level = len(h_match.group(1))
      title = _clean_inline_markdown(h_match.group(2))

      if title:
        while heading_stack and heading_stack[-1][0] >= level:
          heading_stack.pop()
        
        heading_stack.append((level, title))
        blocks.append(
          {
            "type": "heading",
            "level": level,
            "text": title,
            "section_path": [h[1] for h in heading_stack]
          }
        )
      continue
  
    # Liste maddesi (-, *, •, 1.)
    l_match = _MD_LIST_RE.match(line)
    
    if l_match:
      flush_paragraph()
      item_text = _clean_inline_markdown(l_match.group(1))

      if item_text:
        blocks.append(
          {
            "type": "list_item",
            "text": item_text,
            "section_path": [h[1] for h in heading_stack]
          }
        )
      continue

    # Normal paragraf satırı
    para_buf.append(line)
  
  flush_paragraph()
  flush_table()

  return blocks


if __name__ == "__main__":
  import sys

  if len(sys.argv) < 2:
    print("Kullanım: python src/parsers/pdf_parser.py <dosya.pdf>")
    sys.exit(1)
  
  pdf_blocks = parse_pdf(sys.argv[1])
  
  print(f"Belge: {sys.argv[1]} | Toplam blok: {len(pdf_blocks)}\n")

  for i, b in enumerate(pdf_blocks[:25]):
    lvl = f" (L{b['level']})" if b["type"] == "heading" else ""
    sec = " > ".join(b["section_path"]) if b["section_path"] else "Genel"
    print(f"[{i:02d}] {b['type'].upper()}{lvl} | Bölüm: {sec}")
    print(b["text"][:200])
    print("-" * 60)