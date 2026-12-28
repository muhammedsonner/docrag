"""Aşama 6 & 7: Tüm chunking yöntemlerinin (E1-E6 + E5_ctx) embedding ve retrieval karşılaştırması."""

import argparse
import csv
import json
import os
import statistics
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.chunkers import (
    chunk_fixed_size,
    chunk_recursive,
    chunk_semantic,
    contextualize_chunks,
    load_tokenizer,
)
from backend.embeddings import Embedder
from backend.parsers import blocks_to_text, parse_docx
from backend.retrieval import evaluate_retrieval


SUMMARY_CSV = Path(__file__).parent / "results" / "retrieval_eval_summary.csv"
DEFAULT_QUESTIONS_PATH = Path("data/eval_questions.json")


def build_all_chunk_sets(
    blocks: list[dict],
    full_text: str,
    doc_title: str,
    tokenizer,
    embedder: Embedder,
) -> list[tuple[str, str, int, int, list[dict], float]]:
    """Tüm deney konfigürasyonları için (id, yontem, size, overlap, chunks, chunk_ms) üretir."""
    results = []

    fixed_configs = [
        ("E1", 256, 0),
        ("E2", 512, 0),
        ("E3", 768, 0),
        ("E4a", 512, 32),
        ("E4b", 512, 64),
        ("E4c", 512, 128),
    ]
    for exp_id, size, overlap in fixed_configs:
        t0 = time.perf_counter()
        chunks = chunk_fixed_size(full_text, chunk_size=size, overlap=overlap, tokenizer=tokenizer)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        results.append((exp_id, "fixed_size", size, overlap, chunks, dt_ms))

    # E5: Recursive 512
    t0 = time.perf_counter()
    rec_chunks = chunk_recursive(blocks, chunk_size=512, tokenizer=tokenizer)
    rec_ms = (time.perf_counter() - t0) * 1000.0
    results.append(("E5", "recursive", 512, 0, rec_chunks, rec_ms))

    # E5_ctx: Recursive 512 + Belge/Bölüm bağlam satırı (Yapısal Contextual Retrieval)
    t0 = time.perf_counter()
    ctx_chunks = contextualize_chunks(rec_chunks, doc_title=doc_title)
    ctx_ms = rec_ms + (time.perf_counter() - t0) * 1000.0
    results.append(("E5_ctx", "recursive_ctx", 512, 0, ctx_chunks, ctx_ms))

    # E6: Semantic (p=20, min=100, max=512)
    t0 = time.perf_counter()
    sem_chunks, _ = chunk_semantic(
        blocks,
        min_tokens=100,
        max_tokens=512,
        breakpoint_percentile=20.0,
        model=embedder.model,
        tokenizer=tokenizer,
    )
    sem_ms = (time.perf_counter() - t0) * 1000.0
    results.append(("E6", "semantic", 512, 0, sem_chunks, sem_ms))

    return results


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Chunking yöntemleri retrieval değerlendirmesi")
    parser.add_argument("doc_path", nargs="?", help="DOCX dosya yolu (boşsa .env SAMPLE_DOCX_PATH)")
    parser.add_argument("--questions", default=str(DEFAULT_QUESTIONS_PATH), help="Test soruları JSON yolu")
    parser.add_argument(
        "--inspect",
        nargs="?",
        const="ALL",
        help="Soru bazlı 1. sıra chunk önizlemesi ve hataları göster (isteğe bağlı: E5, E5_ctx, E2 vb.)",
    )
    return parser.parse_args()


def print_inspection(exp_id: str, per_query: list[dict], only_misses: bool = False) -> None:
    print(f"\n{'=' * 86}")
    print(f"MANUEL İNCELEME | {exp_id}")
    print("=" * 86)
    shown = 0
    for q in per_query:
        if only_misses and q["top1_relevant"]:
            continue
        shown += 1
        status = "OK " if q["top1_relevant"] else "MISS"
        rank_str = str(q["first_hit_rank"]) if q["first_hit_rank"] is not None else "YOK (bölünmüş)"
        snippet = " ".join(q["top1_text"].split())[:170]
        print(
            f"  [{status}] {q['id']} ({q['category']}) | ilk_dogru_sira={rank_str} "
            f"| top1_chunk=#{q['top1_chunk_id']:02d} (skor={q['top1_score']:.4f})"
        )
        print(f"         Soru  : {q['question']}")
        print(f"         Top-1 : {snippet}...")
    if shown == 0:
        print("  Tüm sorularda Top-1 isabetli!")


def main() -> None:
    load_dotenv()
    args = parse_args()

    doc_path = Path(args.doc_path) if args.doc_path else Path(os.getenv("SAMPLE_DOCX_PATH", "data/sample.docx"))
    questions_path = Path(args.questions)

    eval_questions = json.loads(questions_path.read_text(encoding="utf-8"))
    queries = [q["question"] for q in eval_questions]

    blocks = parse_docx(doc_path)
    full_text = blocks_to_text(blocks)
    doc_title = doc_path.stem.replace("_", " ")

    tokenizer = load_tokenizer()
    embedder = Embedder(max_seq_length=512, num_threads=8)

    # Tüm sorguları tek seferde embed et
    query_embs = embedder.embed_queries(queries)

    print(f"Belge: {doc_path.name} | Blok: {len(blocks)} | Test sorusu: {len(eval_questions)}\n")

    chunk_sets = build_all_chunk_sets(blocks, full_text, doc_title, tokenizer, embedder)

    header = (
        f"{'Deney':<7} | {'Yöntem':<13} | {'Chunk':>5} | {'OrtTok':>6} | "
        f"{'Chunk(ms)':>9} | {'Embed(sn)':>9} | {'Kapsam':>6} | "
        f"{'R@1':>6} | {'R@3':>6} | {'R@5':>6} | {'MRR':>6} | {'nDCG@5':>6}"
    )
    print(header)
    print("-" * len(header))

    summary_rows = []
    all_details: dict[str, list[dict]] = {}

    for exp_id, method, size, overlap, chunks, chunk_ms in chunk_sets:
        texts_to_embed = [c.get("embed_text", c["text"]) for c in chunks]

        t0 = time.perf_counter()
        doc_embs = embedder.embed_documents(texts_to_embed, batch_size=8)
        embed_sec = time.perf_counter() - t0

        metrics, per_query = evaluate_retrieval(
            chunks=chunks,
            query_embs=query_embs,
            doc_embs=doc_embs,
            eval_questions=eval_questions,
            ks=(1, 3, 5),
        )
        all_details[exp_id] = per_query

        avg_tok = statistics.mean(c["token_count"] for c in chunks)
        covered = f"{int(metrics['covered_queries'])}/{int(metrics['n_queries'])}"

        print(
            f"{exp_id:<7} | {method:<13} | {len(chunks):>5} | {avg_tok:>6.1f} | "
            f"{chunk_ms:>9.1f} | {embed_sec:>9.2f} | {covered:>6} | "
            f"{metrics['recall@1']:>5.1f}% | {metrics['recall@3']:>5.1f}% | {metrics['recall@5']:>5.1f}% | "
            f"{metrics['mrr']:>6.4f} | {metrics['ndcg@5']:>6.4f}"
        )

        summary_rows.append(
            {
                "deney": exp_id,
                "yontem": method,
                "chunk_size": size,
                "overlap": overlap,
                "chunk_sayisi": len(chunks),
                "ort_token": round(avg_tok, 1),
                "chunk_sure_ms": round(chunk_ms, 2),
                "embed_sure_sn": round(embed_sec, 2),
                "kapsanan_soru": int(metrics["covered_queries"]),
                "toplam_soru": int(metrics["n_queries"]),
                "recall_1": round(metrics["recall@1"], 2),
                "recall_3": round(metrics["recall@3"], 2),
                "recall_5": round(metrics["recall@5"], 2),
                "mrr": round(metrics["mrr"], 4),
                "ndcg_5": round(metrics["ndcg@5"], 4),
            }
        )

    SUMMARY_CSV.parent.mkdir(parents=True, exist_ok=True)
    with SUMMARY_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        writer.writeheader()
        writer.writerows(summary_rows)

    print(f"\nSonuçlar kaydedildi: {SUMMARY_CSV}")

    # Varsayılan olarak kaçırılan (Top-1 olmayan) soruları özetle; --inspect verilirse tam inceleme göster
    if args.inspect:
        target = args.inspect.lower()
        for exp_id, per_query in all_details.items():
            if target != "all" and exp_id.lower() != target:
                continue
            print_inspection(exp_id, per_query, only_misses=False)
    else:
        print("\n--- Top-1 Kaçırılan Sorular (Özet) ---")
        for exp_id, per_query in all_details.items():
            misses = [
                f"{q['id']}(sıra:{q['first_hit_rank'] if q['first_hit_rank'] else 'bölünmüş'})"
                for q in per_query
                if not q["top1_relevant"]
            ]
            print(f"  {exp_id:<7}: {', '.join(misses) if misses else 'Yok (15/15 Top-1)'}")


if __name__ == "__main__":
    main()
