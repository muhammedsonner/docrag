"""Aşama 2 & 3 deneyi: Fixed-size (256/512/768) ve Overlap (32/64/128) karşılaştırması."""

import argparse
import csv
import os
import statistics
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

# Proje kök dizinini import yoluna ekle
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.chunkers import chunk_fixed_size, load_tokenizer
from backend.parsers import blocks_to_text, parse_docx


CONFIGS = [
    ("E1", 256, 0),
    ("E2", 512, 0),
    ("E3", 768, 0),
    ("E4a", 512, 32),
    ("E4b", 512, 64),
    ("E4c", 512, 128),
]

SUMMARY_CSV = Path(__file__).parent / "results" / "fixed_size_summary.csv"


def format_preview(text: str, edge_chars: int = 160, full: bool = False) -> str:
    """Chunk metninin tam halini veya baş/son kesim sınırlarını döndürür."""
    one_line = " ".join(text.split())
    if full or len(one_line) <= edge_chars * 2 + 20:
        return one_line
    return f"{one_line[:edge_chars]}  [...]  {one_line[-edge_chars:]}"


def print_config_preview(exp_id: str, chunk_size: int, overlap: int, chunks: list[dict], full: bool = False) -> None:
    print(f"\n{'=' * 78}")
    print(f"ÖNİZLEME | {exp_id} (chunk_size={chunk_size}, overlap={overlap}) — {len(chunks)} chunk")
    print("=" * 78)
    for c in chunks:
        print(
            f"  [Chunk {c['chunk_id']:02d}] "
            f"tokens={c['token_count']} ({c['start_token']}..{c['end_token']}) "
            f"| overlap_prev={c['overlap_with_prev']}"
        )
        print(f"    {format_preview(c['text'], full=full)}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fixed-size ve overlap chunking deneyi")
    parser.add_argument("doc_path", nargs="?", help="DOCX dosya yolu (boşsa .env SAMPLE_DOCX_PATH)")
    parser.add_argument("--exp", help="Sadece belirli bir deneyin önizlemesini göster (ör. E2, E4b)")
    parser.add_argument("--full", action="store_true", help="Chunk metinlerini kısaltmadan tam yazdır")
    parser.add_argument("--no-preview", action="store_true", help="Önizlemeleri gizle, sadece özet tabloyu yazdır")
    return parser.parse_args()


def main() -> None:
    load_dotenv()
    args = parse_args()
    doc_path = Path(args.doc_path) if args.doc_path else Path(os.getenv("SAMPLE_DOCX_PATH", "data/sample.docx"))

    blocks = parse_docx(doc_path)
    full_text = blocks_to_text(blocks)

    tokenizer = load_tokenizer()
    total_tokens = len(tokenizer.encode(full_text, add_special_tokens=False))
    print(f"Belge: {doc_path.name} | Blok: {len(blocks)} | Toplam token: {total_tokens}\n")

    header = f"{'Deney':<5} | {'Size':>4} | {'Overlap':>7} | {'Chunk':>5} | {'Min':>4} | {'Ort':>6} | {'Maks':>4} | {'Süre (ms)':>9} | Doğrulama"
    print(header)
    print("-" * len(header))

    rows = []
    all_results: list[tuple[str, int, int, list[dict]]] = []

    for exp_id, chunk_size, overlap in CONFIGS:
        t0 = time.perf_counter()
        chunks = chunk_fixed_size(full_text, chunk_size=chunk_size, overlap=overlap, tokenizer=tokenizer)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        counts = [c["token_count"] for c in chunks]
        max_ok = all(c <= chunk_size for c in counts)
        coverage_ok = chunks[0]["start_token"] == 0 and chunks[-1]["end_token"] == total_tokens
        overlap_ok = all(c["overlap_with_prev"] == overlap for c in chunks[1:])
        status = "OK" if (max_ok and coverage_ok and overlap_ok) else "HATA"

        print(
            f"{exp_id:<5} | {chunk_size:>4} | {overlap:>7} | {len(chunks):>5} | "
            f"{min(counts):>4} | {statistics.mean(counts):>6.1f} | {max(counts):>4} | "
            f"{elapsed_ms:>9.2f} | {status}"
        )

        rows.append(
            {
                "deney": exp_id,
                "yontem": "fixed_size",
                "chunk_size": chunk_size,
                "overlap": overlap,
                "toplam_belge_token": total_tokens,
                "chunk_sayisi": len(chunks),
                "min_token": min(counts),
                "ort_token": round(statistics.mean(counts), 1),
                "maks_token": max(counts),
                "sure_ms": round(elapsed_ms, 2),
                "dogrulama": status,
            }
        )
        all_results.append((exp_id, chunk_size, overlap, chunks))

    SUMMARY_CSV.parent.mkdir(parents=True, exist_ok=True)
    with SUMMARY_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nÖzet metrikler kaydedildi: {SUMMARY_CSV}")

    if not args.no_preview:
        for exp_id, chunk_size, overlap, chunks in all_results:
            if args.exp and exp_id.lower() != args.exp.lower():
                continue
            print_config_preview(exp_id, chunk_size, overlap, chunks, full=args.full)


if __name__ == "__main__":
    main()
