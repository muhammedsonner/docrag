"""Aşama 4 deneyi: Recursive chunking (başlık/paragraf/tablo/cümle sınırları + metadata)."""

import argparse
import csv
import os
import statistics
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.chunkers import chunk_recursive, load_tokenizer
from backend.parsers import parse_docx


CONFIGS = [
    ("E5_256", 256),
    ("E5", 512),
    ("E5_768", 768),
]

SUMMARY_CSV = Path(__file__).parent / "results" / "recursive_summary.csv"


def format_preview(text: str, edge_chars: int = 160, full: bool = False) -> str:
    one_line = " ".join(text.split())
    if full or len(one_line) <= edge_chars * 2 + 20:
        return one_line
    return f"{one_line[:edge_chars]}  [...]  {one_line[-edge_chars:]}"


def print_config_preview(exp_id: str, chunk_size: int, chunks: list[dict], full: bool = False) -> None:
    print(f"\n{'=' * 78}")
    print(f"ÖNİZLEME | {exp_id} (recursive, chunk_size={chunk_size}) — {len(chunks)} chunk")
    print("=" * 78)
    for c in chunks:
        sec = " > ".join(c["section_path"]) if c["section_path"] else "Kapak / Üst Bilgi"
        btypes = ", ".join(c["block_types"])
        print(f"  [Chunk {c['chunk_id']:02d}] tokens={c['token_count']} | bölüm={sec}")
        print(f"    bloklar=[{btypes}]")
        print(f"    {format_preview(c['text'], full=full)}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Recursive chunking deneyi")
    parser.add_argument("doc_path", nargs="?", help="DOCX dosya yolu (boşsa .env SAMPLE_DOCX_PATH)")
    parser.add_argument("--exp", help="Sadece belirli bir deneyin önizlemesini göster (ör. E5)")
    parser.add_argument("--full", action="store_true", help="Chunk metinlerini kısaltmadan tam yazdır")
    parser.add_argument("--no-preview", action="store_true", help="Önizlemeleri gizle, sadece özet tabloyu yazdır")
    return parser.parse_args()


def main() -> None:
    load_dotenv()
    args = parse_args()
    doc_path = Path(args.doc_path) if args.doc_path else Path(os.getenv("SAMPLE_DOCX_PATH", "data/sample.docx"))

    blocks = parse_docx(doc_path)
    tokenizer = load_tokenizer()
    print(f"Belge: {doc_path.name} | Blok: {len(blocks)}\n")

    header = f"{'Deney':<6} | {'Size':>4} | {'Chunk':>5} | {'Min':>4} | {'Ort':>6} | {'Maks':>4} | {'Süre (ms)':>9} | Doğrulama"
    print(header)
    print("-" * len(header))

    rows = []
    all_results: list[tuple[str, int, list[dict]]] = []

    for exp_id, chunk_size in CONFIGS:
        t0 = time.perf_counter()
        chunks = chunk_recursive(blocks, chunk_size=chunk_size, tokenizer=tokenizer)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        counts = [c["token_count"] for c in chunks]
        max_ok = all(c <= chunk_size for c in counts)
        status = "OK" if (chunks and max_ok) else "HATA"

        print(
            f"{exp_id:<6} | {chunk_size:>4} | {len(chunks):>5} | "
            f"{min(counts):>4} | {statistics.mean(counts):>6.1f} | {max(counts):>4} | "
            f"{elapsed_ms:>9.2f} | {status}"
        )

        rows.append(
            {
                "deney": exp_id,
                "yontem": "recursive",
                "chunk_size": chunk_size,
                "overlap": 0,
                "chunk_sayisi": len(chunks),
                "min_token": min(counts),
                "ort_token": round(statistics.mean(counts), 1),
                "maks_token": max(counts),
                "sure_ms": round(elapsed_ms, 2),
                "dogrulama": status,
            }
        )
        all_results.append((exp_id, chunk_size, chunks))

    SUMMARY_CSV.parent.mkdir(parents=True, exist_ok=True)
    with SUMMARY_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nÖzet metrikler kaydedildi: {SUMMARY_CSV}")

    if not args.no_preview:
        for exp_id, chunk_size, chunks in all_results:
            if args.exp and exp_id.lower() != args.exp.lower():
                continue
            print_config_preview(exp_id, chunk_size, chunks, full=args.full)


if __name__ == "__main__":
    main()
