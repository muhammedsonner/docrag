"""Çoklu belge (5 DOCX) testi: E5 (Recursive) vs E5_doc (Belge Etiketi) vs E5_ctx (Belge + Bölüm)."""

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

from backend.chunkers import chunk_recursive, contextualize_chunks, load_tokenizer
from backend.embeddings import Embedder
from backend.parsers import parse_docx
from backend.retrieval import is_chunk_relevant


DEFAULT_CONFIG = Path("data/eval_questions_multi.json")
SUMMARY_CSV = Path(__file__).parent / "results" / "multi_doc_eval_summary.csv"


def _ndcg_at_k(relevances: list[int], total_relevant: int, k: int) -> float:
    if total_relevant == 0:
        return 0.0
    dcg = sum(rel / math.log2(rank + 2) for rank, rel in enumerate(relevances[:k]) if rel > 0)
    idcg = sum(1.0 / math.log2(rank + 2) for rank in range(min(total_relevant, k)))
    return dcg / idcg if idcg > 0 else 0.0


def evaluate_multi_doc(
    chunks: list[dict],
    query_embs: np.ndarray,
    doc_embs: np.ndarray,
    eval_questions: list[dict],
    ks: tuple[int, ...] = (1, 3, 5),
) -> tuple[dict[str, float], list[dict]]:
    scores = query_embs @ doc_embs.T
    n_q = len(eval_questions)
    max_k = max(ks)

    recall_hits = {k: 0 for k in ks}
    doc_top1_hits = 0
    rr_sum = 0.0
    ndcg_sum = 0.0
    covered = 0
    per_query: list[dict] = []

    for qi, item in enumerate(eval_questions):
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
        for k in ks:
            if first_hit is not None and first_hit <= k:
                recall_hits[k] += 1

        top1 = chunks[ranked[0]]
        if top1["source_doc"] == expected_doc:
            doc_top1_hits += 1

        rr = (1.0 / first_hit) if first_hit is not None else 0.0
        rr_sum += rr
        ndcg = _ndcg_at_k(ranked_rels, total_rel, max_k)
        ndcg_sum += ndcg

        per_query.append(
            {
                "id": item["id"],
                "expected_doc": expected_doc,
                "got_doc": top1["source_doc"],
                "first_hit_rank": first_hit,
                "top1_relevant": bool(rel_flags[ranked[0]]),
                "top1_score": float(row[ranked[0]]),
                "question": item["question"],
            }
        )

    summary = {
        "n_queries": float(n_q),
        "covered": float(covered),
        "doc_acc@1": 100.0 * doc_top1_hits / n_q,
        "recall@1": 100.0 * recall_hits[1] / n_q,
        "recall@3": 100.0 * recall_hits[3] / n_q,
        "recall@5": 100.0 * recall_hits[5] / n_q,
        "mrr": rr_sum / n_q,
        f"ndcg@{max_k}": ndcg_sum / n_q,
    }
    return summary, per_query


def main() -> None:
    parser = argparse.ArgumentParser(description="Çoklu belge retrieval değerlendirmesi")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG), help="Belge listesi ve test soruları JSON yolu")
    args = parser.parse_args()

    payload = json.loads(Path(args.config).read_text(encoding="utf-8"))
    doc_specs = [(d["id"], d["label"], Path(d["path"])) for d in payload["documents"]]
    eval_questions = payload["questions"]
    queries = [q["question"] for q in eval_questions]

    tokenizer = load_tokenizer()
    embedder = Embedder(max_seq_length=512, num_threads=8)
    query_embs = embedder.embed_queries(queries)

    base_chunks: list[dict] = []
    doc_only_chunks: list[dict] = []
    full_ctx_chunks: list[dict] = []

    for doc_id, doc_label, doc_path in doc_specs:
        blocks = parse_docx(doc_path)
        rec = chunk_recursive(blocks, chunk_size=512, tokenizer=tokenizer)
        for c in rec:
            c["source_doc"] = doc_id
            c["doc_label"] = doc_label
            base_chunks.append(c)
            doc_only_chunks.append({**c, "embed_text": f"Belge: {doc_label}\n\n{c['text']}"})
        full_ctx_chunks.extend(contextualize_chunks(rec, doc_title=doc_label))

    print(
        f"Çoklu belge havuzu: {len(doc_specs)} DOCX | Toplam chunk: {len(base_chunks)} "
        f"| Ort. token: {statistics.mean(c['token_count'] for c in base_chunks):.1f} "
        f"| Test sorusu: {len(eval_questions)}\n",
        flush=True,
    )

    configs = [
        ("E5", "recursive", base_chunks),
        ("E5_doc", "recursive_doc", doc_only_chunks),
        ("E5_ctx", "recursive_ctx", full_ctx_chunks),
    ]

    header = (
        f"{'Deney':<7} | {'Yöntem':<13} | {'Chunk':>5} | {'Embed(sn)':>9} | "
        f"{'Kapsam':>6} | {'Belge@1':>7} | {'R@1':>6} | {'R@3':>6} | {'R@5':>6} | {'MRR':>6} | {'nDCG@5':>6}"
    )
    print(header, flush=True)
    print("-" * len(header), flush=True)

    rows = []
    details_map: dict[str, list[dict]] = {}

    for exp_id, method, chunks in configs:
        texts = [c.get("embed_text", c["text"]) for c in chunks]
        t0 = time.perf_counter()
        doc_embs = embedder.embed_documents(texts, batch_size=8)
        embed_sec = time.perf_counter() - t0

        metrics, per_q = evaluate_multi_doc(chunks, query_embs, doc_embs, eval_questions)
        details_map[exp_id] = per_q

        covered_str = f"{int(metrics['covered'])}/{int(metrics['n_queries'])}"
        print(
            f"{exp_id:<7} | {method:<13} | {len(chunks):>5} | {embed_sec:>9.2f} | "
            f"{covered_str:>6} | {metrics['doc_acc@1']:>6.1f}% | "
            f"{metrics['recall@1']:>5.1f}% | {metrics['recall@3']:>5.1f}% | {metrics['recall@5']:>5.1f}% | "
            f"{metrics['mrr']:>6.4f} | {metrics['ndcg@5']:>6.4f}",
            flush=True,
        )

        rows.append(
            {
                "deney": exp_id,
                "yontem": method,
                "belge_sayisi": len(doc_specs),
                "chunk_sayisi": len(chunks),
                "embed_sure_sn": round(embed_sec, 2),
                "kapsanan_soru": int(metrics["covered"]),
                "toplam_soru": int(metrics["n_queries"]),
                "belge_isabet_1": round(metrics["doc_acc@1"], 2),
                "recall_1": round(metrics["recall@1"], 2),
                "recall_3": round(metrics["recall@3"], 2),
                "recall_5": round(metrics["recall@5"], 2),
                "mrr": round(metrics["mrr"], 4),
                "ndcg_5": round(metrics["ndcg@5"], 4),
            }
        )

    SUMMARY_CSV.parent.mkdir(parents=True, exist_ok=True)
    with SUMMARY_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nSonuçlar kaydedildi: {SUMMARY_CSV}", flush=True)
    print("\n--- Top-1 Kaçırılan Sorular ---", flush=True)
    for exp_id, per_q in details_map.items():
        misses = [
            f"{q['id']}(beklenen:{q['expected_doc']}, gelen:{q['got_doc']}, sıra:{q['first_hit_rank'] or 'yok'})"
            for q in per_q
            if not q["top1_relevant"]
        ]
        print(f"  {exp_id:<7}: {', '.join(misses) if misses else 'Yok (20/20 Top-1)'}", flush=True)


if __name__ == "__main__":
    main()
