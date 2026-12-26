import os
import sys
from pathlib import Path

from docx import Document
from dotenv import load_dotenv

load_dotenv()

doc_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.getenv("SAMPLE_DOCX_PATH", "data/sample.docx"))
doc = Document(doc_path)

print(len(doc.paragraphs))

for i, paragraph in enumerate(doc.paragraphs):
    text = paragraph.text.strip()

    if not text:
        continue

    print(f"\n[{i}] Style: {paragraph.style.name}")
    print(text)


for i, table in enumerate(doc.tables):
    print(f"\n--- Tablo {i + 1} ---")

    for row in table.rows:
        print(" | ".join(cell.text for cell in row.cells))
