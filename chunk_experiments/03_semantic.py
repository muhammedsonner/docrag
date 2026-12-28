"""Aşama 5 deneyi: Semantic chunking (cümle embedding benzerliği düşüşlerinden bölme)."""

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

from backend.chunkers import chunk_semantic, load_embedding_model, load_tokenizer
from backend.parsers import parse_docx


CONFIGS = [
    # (deney_id, min_tokens, max_tokens, breakpoint_percentile)
    ("E6_p15", 100, 512, 15.0),
    ("E6", 100, 512, 20.0),
    ("E6_p30", 100, 512, 30.0),
]

SUMMARY_CSV = Path(__file__).parent / "results" / "semantic_summary.csv"


def format_preview(text: str, edge_chars: int = 160, full: bool = False) -> str:
    one_line = " ".join(text.split())
    if full or len(one_line) <= edge_chars * 2 + 20:
        return one_line
    return f"{one_line[:edge_chars]}  [...]  {one_line[-edge_chars:]}"


def print_config_preview(exp_id: str, pct: float, threshold: float, chunks: list[dict], full: bool = False) -> None:
    print(f"\n{'=' * 78}")
    print(f"ÖNİZLEME | {exp_id} (semantic, p={pct:.0f}, eşik={threshold:.4f}) — {len(chunks)} chunk")
    print("=" * 78)
    for c in chunks:
        sec = " > ".join(c["section_path"]) if c["section_path"] else "Kapak / Üst Bilgi"
        bsim = f"{c['boundary_similarity']:.4f}" if c["boundary_similarity"] is not None else "başlangıç"
        print(
            f"  [Chunk {c['chunk_id']:02d}] tokens={c['token_count']} | "
            f"birim={c['unit_count']} | sınır_benzerliği={bsim} | bölüm={sec}"
        )
        print(f"    {format_preview(c['text'], full=full)}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Semantic chunking deneyi")
    parser.add_argument("doc_path", nargs="?", help="DOCX dosya yolu (boşsa .env SAMPLE_DOCX_PATH)")
    parser.add_argument("--exp", help="Sadece belirli bir deneyin önizlemesini göster (ör. E6)")
    parser.add_argument("--full", action="store_true", help="Chunk metinlerini kısaltmadan tam yazdır")
    parser.add_argument("--no-preview", action="store_true", help="Önizlemeleri gizle, sadece özet tabloyu yazdır")
    return parser.parse_args()


def main() -> None:
    load_dotenv()
    args = parse_args()
    doc_path = Path(args.doc_path) if args.doc_path else Path(os.getenv("SAMPLE_DOCX_PATH", "data/sample.docx"))

    blocks = parse_docx(doc_path)
    tokenizer = load_tokenizer()
    model = load_embedding_model()

    print(f"Belge: {doc_path.name} | Blok: {len(blocks)}\n")

    header = (
        f"{'Deney':<6} | {'P(%)':>4} | {'Eşik':>6} | {'Chunk':>5} | "
        f"{'Min':>4} | {'Ort':>6} | {'Maks':>4} | {'Süre (sn)':>9} | Doğrulama"
    )
    print(header)
    print("-" * len(header))

    rows = []
    all_results: list[tuple[str, float, float, list[dict]]] = []

    for exp_id, min_tok, max_tok, pct in CONFIGS:
        t0 = time.perf_counter()
        chunks, stats = chunk_semantic(
            blocks,
            min_tokens=min_tok,
            max_tokens=max_tok,
            breakpoint_percentile=pct,
            model=model,
            tokenizer=tokenizer,
        )
        elapsed_s = time.perf_counter() - t0

        counts = [c["token_count"] for c in chunks]
        max_ok = all(c <= max_tok for c in counts)
        status = "OK" if (chunks and max_ok) else "HATA"

        print(
            f"{exp_id:<6} | {pct:>4.0f} | {stats['threshold']:>6.4f} | {len(chunks):>5} | "
            f"{min(counts):>4} | {statistics.mean(counts):>6.1f} | {max(counts):>4} | "
            f"{elapsed_s:>9.2f} | {status}"
        )

        rows.append(
            {
                "deney": exp_id,
                "yontem": "semantic",
                "min_tokens_ayar": min_tok,
                "max_tokens_ayar": max_tok,
                "breakpoint_percentile": pct,
                "esik_benzerlik": round(stats["threshold"], 4),
                "birim_sayisi": int(stats["unit_count"]),
                "chunk_sayisi": len(chunks),
                "min_token": min(counts),
                "ort_token": round(statistics.mean(counts), 1),
                "maks_token": max(counts),
                "sure_sn": round(elapsed_s, 2),
                "dogrulama": status,
            }
        )
        all_results.append((exp_id, pct, stats["threshold"], chunks))

    SUMMARY_CSV.parent.mkdir(parents=True, exist_ok=True)
    with SUMMARY_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nÖzet metrikler kaydedildi: {SUMMARY_CSV}")

    if not args.no_preview:
        for exp_id, pct, threshold, chunks in all_results:
            if args.exp and exp_id.lower() != args.exp.lower():
                continue
            print_config_preview(exp_id, pct, threshold, chunks, full=args.full)


if __name__ == "__main__":
    main()
