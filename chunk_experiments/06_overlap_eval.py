"""Deney 06: Bölüm içi recursive chunking overlap testi (E5_doc: overlap 0 vs 48 vs 64 vs 96 vs 128).

Hem 5 ayrı belge (eval_questions_multi.json) hem birleşik büyük rapor (eval_questions.json)
üzerinde bölüm sınırı korunarak overlap'in retrieval kalitesine etkisini ölçer.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.chunkers import chunk_recursive, load_tokenizer
from backend.embeddings import Embedder
from backend.parsers import parse_docx
from backend.retrieval import evaluate_retrieval, is_chunk_relevant

MULTI_CONFIG = ROOT / "data" / "eval_questions_multi.json"
SINGLE_DOC = ROOT / "data" / "AppAnalyzer_Kontrol_1_5.docx"
SINGLE_QUESTIONS = ROOT / "data" / "eval_questions.json"
OUT_CSV = Path(__file__).parent / "results" / "overlap_eval_summary.csv"

OVERLAPS = (0, 48, 64, 96, 128)


def _ndcg_at_k(relevances: list[int], total_relevant: int, k: int) -> float:
    if total_relevant == 0:
        return 0.0
    dcg = sum(rel / math.log2(rank + 2) for rank, rel in enumerate(relevances[:k]) if rel > 0)
    idcg = sum(1.0 / math.log2(rank + 2) for rank in range(min(total_relevant, k)))
    return dcg / idcg if idcg > 0 else 0.0


def _eval_multi(chunks: list[dict], q_embs: np.ndarray, d_embs: np.ndarray, questions: list[dict]) -> dict[str, float]:
    scores = q_embs @ d_embs.T
    n_q = len(questions)
    r1 = r3 = r5 = doc1 = covered = 0
    rr_sum = ndcg_sum = 0.0

    for qi, item in enumerate(questions):
        expected_doc = item["expected_doc"]
        evidence = item["expected_evidence"]
        rel_flags = [
            1 if (c["source_doc"] == expected_doc and is_chunk_relevant(c["text"], evidence)) else 0
            for c in chunks
        ]
        total_rel = sum(rel_flags)
        if total_rel > 0:
            covered += 1

        row = scores[qi]
        ranked = [int(i) for i in np.argsort(-row)]
        ranked_rels = [rel_flags[i] for i in ranked]

        first_hit = next((r + 1 for r, rel in enumerate(ranked_rels) if rel == 1), None)
        if first_hit is not None:
            if first_hit <= 1:
                r1 += 1
            if first_hit <= 3:
                r3 += 1
            if first_hit <= 5:
                r5 += 1
            rr_sum += 1.0 / first_hit

        if chunks[ranked[0]]["source_doc"] == expected_doc:
            doc1 += 1
        ndcg_sum += _ndcg_at_k(ranked_rels, total_rel, 5)

    return {
        "kapsanan": covered,
        "toplam": n_q,
        "belge_isabet_1": round(100.0 * doc1 / n_q, 2),
        "recall_1": round(100.0 * r1 / n_q, 2),
        "recall_3": round(100.0 * r3 / n_q, 2),
        "recall_5": round(100.0 * r5 / n_q, 2),
        "mrr": round(rr_sum / n_q, 4),
        "ndcg_5": round(ndcg_sum / n_q, 4),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Bölüm içi recursive overlap testi")
    parser.add_argument("--set", choices=["all", "multi", "single"], default="all")
    args = parser.parse_args()

    tok = load_tokenizer()
    embedder = Embedder(max_seq_length=512, num_threads=8)

    rows: list[dict] = []
    if args.set != "all" and OUT_CSV.exists():
        with OUT_CSV.open("r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        target_set = "multi_doc_5" if args.set == "multi" else "single_large_doc"
        rows = [r for r in rows if r.get("set") != target_set]

    header = (
        f"{'Overlap':>7} | {'Chunk':>5} | {'Ort.Tok':>7} | {'OvChunk':>7} | "
        f"{'Embed(sn)':>9} | {'Belge@1':>7} | {'R@1':>6} | {'R@3':>6} | {'R@5':>6} | {'MRR':>6} | {'nDCG@5':>6}"
    )

    # --- 1) Çoklu Belge Testi (5 DOCX, E5_doc) ---
    if args.set in ("all", "multi"):
        multi_payload = json.loads(MULTI_CONFIG.read_text(encoding="utf-8"))
        multi_docs = [(d["id"], d["label"], parse_docx(ROOT / d["path"])) for d in multi_payload["documents"]]
        multi_questions = multi_payload["questions"]
        multi_q_embs = embedder.embed_queries([q["question"] for q in multi_questions])

        print("=== 1) Çoklu Belge (5 DOCX, E5_doc) Overlap Karşılaştırması ===", flush=True)
        print(header, flush=True)
        print("-" * len(header), flush=True)

        for ov in OVERLAPS:
            chunks: list[dict] = []
            for doc_id, doc_label, blocks in multi_docs:
                rec = chunk_recursive(blocks, chunk_size=512, overlap=ov, tokenizer=tok)
                for c in rec:
                    c["source_doc"] = doc_id
                    c["embed_text"] = f"Belge: {doc_label}\n\n{c['text']}"
                    chunks.append(c)

            ov_count = sum(1 for c in chunks if "overlap" in c.get("block_types", []))
            avg_tok = statistics.mean(c["token_count"] for c in chunks)

            t0 = time.perf_counter()
            d_embs = embedder.embed_documents([c["embed_text"] for c in chunks], batch_size=8)
            embed_sec = time.perf_counter() - t0

            m = _eval_multi(chunks, multi_q_embs, d_embs, multi_questions)
            print(
                f"{ov:>7} | {len(chunks):>5} | {avg_tok:>7.1f} | {ov_count:>7} | "
                f"{embed_sec:>9.2f} | {m['belge_isabet_1']:>6.1f}% | "
                f"{m['recall_1']:>5.1f}% | {m['recall_3']:>5.1f}% | {m['recall_5']:>5.1f}% | "
                f"{m['mrr']:>6.4f} | {m['ndcg_5']:>6.4f}",
                flush=True,
            )
            rows.append(
                {
                    "set": "multi_doc_5",
                    "overlap": ov,
                    "chunk_sayisi": len(chunks),
                    "overlap_alan_chunk": ov_count,
                    "ort_token": round(avg_tok, 1),
                    "embed_sure_sn": round(embed_sec, 2),
                    **m,
                }
            )

    # --- 2) Tek Büyük Belge Testi (AppAnalyzer_Kontrol_1_5.docx) ---
    if args.set in ("all", "single") and SINGLE_DOC.exists() and SINGLE_QUESTIONS.exists():
        single_blocks = parse_docx(SINGLE_DOC)
        single_questions = json.loads(SINGLE_QUESTIONS.read_text(encoding="utf-8"))
        single_q_embs = embedder.embed_queries([q["question"] for q in single_questions])

        print("\n=== 2) Tek Büyük Belge (AppAnalyzer_Kontrol_1_5.docx, E5_doc) Overlap Karşılaştırması ===", flush=True)
        print(header, flush=True)
        print("-" * len(header), flush=True)

        for ov in OVERLAPS:
            rec = chunk_recursive(single_blocks, chunk_size=512, overlap=ov, tokenizer=tok)
            for c in rec:
                c["embed_text"] = f"Belge: AppAnalyzer Kontrol 1-5\n\n{c['text']}"
            ov_count = sum(1 for c in rec if "overlap" in c.get("block_types", []))
            avg_tok = statistics.mean(c["token_count"] for c in rec)

            t0 = time.perf_counter()
            d_embs = embedder.embed_documents([c["embed_text"] for c in rec], batch_size=8)
            embed_sec = time.perf_counter() - t0

            summary, _ = evaluate_retrieval(rec, single_q_embs, d_embs, single_questions)
            r1 = round(summary["recall@1"], 2)
            r3 = round(summary["recall@3"], 2)
            r5 = round(summary["recall@5"], 2)
            mrr = round(summary["mrr"], 4)
            ndcg = round(summary["ndcg@5"], 4)

            print(
                f"{ov:>7} | {len(rec):>5} | {avg_tok:>7.1f} | {ov_count:>7} | "
                f"{embed_sec:>9.2f} | {'100.0%':>7} | "
                f"{r1:>5.1f}% | {r3:>5.1f}% | {r5:>5.1f}% | "
                f"{mrr:>6.4f} | {ndcg:>6.4f}",
                flush=True,
            )
            rows.append(
                {
                    "set": "single_large_doc",
                    "overlap": ov,
                    "chunk_sayisi": len(rec),
                    "overlap_alan_chunk": ov_count,
                    "ort_token": round(avg_tok, 1),
                    "embed_sure_sn": round(embed_sec, 2),
                    "kapsanan": int(summary["covered_queries"]),
                    "toplam": int(summary["n_queries"]),
                    "belge_isabet_1": 100.0,
                    "recall_1": r1,
                    "recall_3": r3,
                    "recall_5": r5,
                    "mrr": mrr,
                    "ndcg_5": ndcg,
                }
            )

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nSonuçlar kaydedildi: {OUT_CSV}", flush=True)


if __name__ == "__main__":
    main()
