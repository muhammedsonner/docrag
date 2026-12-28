"""Bellek içi kosinüs benzerliği araması ve retrieval değerlendirme metrikleri (Aşama 6 & 7)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np


def retrieve_top_k(
    query_embs: np.ndarray,
    doc_embs: np.ndarray,
    top_k: int = 5,
) -> list[list[tuple[int, float]]]:
    """L2-normalize sorgu ve doküman vektörleri için en yüksek skorlu top_k sonucu döndürür."""
    scores = query_embs @ doc_embs.T  # (n_queries, n_docs)
    k = min(top_k, doc_embs.shape[0])
    results: list[list[tuple[int, float]]] = []
    for row in scores:
        top_indices = np.argsort(-row)[:k]
        results.append([(int(idx), float(row[idx])) for idx in top_indices])
    return results


def is_chunk_relevant(
    chunk_text: str,
    expected_evidence: list[str],
    match_all: bool = True,
) -> bool:
    """Chunk metninin beklenen kanıt ifadelerini içerip içermediğini kontrol eder."""
    haystack = " ".join(chunk_text.lower().split())
    checks = [" ".join(ev.lower().split()) in haystack for ev in expected_evidence]
    return all(checks) if match_all else any(checks)


def _ndcg_at_k(relevances: list[int], total_relevant: int, k: int) -> float:
    if total_relevant == 0:
        return 0.0
    dcg = sum(rel / math.log2(rank + 2) for rank, rel in enumerate(relevances[:k]) if rel > 0)
    ideal_hits = min(total_relevant, k)
    idcg = sum(1.0 / math.log2(rank + 2) for rank in range(ideal_hits))
    return dcg / idcg if idcg > 0 else 0.0


def evaluate_retrieval(
    chunks: list[dict[str, Any]],
    query_embs: np.ndarray,
    doc_embs: np.ndarray,
    eval_questions: list[dict[str, Any]],
    ks: tuple[int, ...] = (1, 3, 5),
) -> tuple[dict[str, float], list[dict[str, Any]]]:
    """Chunking yöntemini Recall@K, MRR ve nDCG@K metrikleriyle değerlendirir."""
    scores = query_embs @ doc_embs.T  # (n_queries, n_chunks)
    n_queries = len(eval_questions)
    max_k = max(ks)

    recall_hits = {k: 0 for k in ks}
    rr_sum = 0.0
    ndcg_sum = 0.0
    covered_queries = 0
    per_query: list[dict[str, Any]] = []

    for q_idx, item in enumerate(eval_questions):
        evidence = item["expected_evidence"]
        match_all = item.get("match_all", True)

        # Her chunk'ın bu soru için ilgili olup olmadığını (orijinal text üzerinden) belirle
        rel_flags = [1 if is_chunk_relevant(c["text"], evidence, match_all=match_all) else 0 for c in chunks]
        total_rel = sum(rel_flags)
        if total_rel > 0:
            covered_queries += 1

        row = scores[q_idx]
        ranked_indices = [int(i) for i in np.argsort(-row)]
        ranked_rels = [rel_flags[i] for i in ranked_indices]

        first_hit_rank: int | None = None
        for rank_0, rel in enumerate(ranked_rels):
            if rel == 1:
                first_hit_rank = rank_0 + 1
                break

        for k in ks:
            if first_hit_rank is not None and first_hit_rank <= k:
                recall_hits[k] += 1

        rr = (1.0 / first_hit_rank) if first_hit_rank is not None else 0.0
        rr_sum += rr
        ndcg = _ndcg_at_k(ranked_rels, total_rel, max_k)
        ndcg_sum += ndcg

        top1_idx = ranked_indices[0]
        per_query.append(
            {
                "id": item["id"],
                "question": item["question"],
                "category": item.get("category", ""),
                "total_relevant_chunks": total_rel,
                "first_hit_rank": first_hit_rank,
                "rr": rr,
                f"ndcg@{max_k}": ndcg,
                "top1_chunk_id": chunks[top1_idx]["chunk_id"],
                "top1_score": float(row[top1_idx]),
                "top1_relevant": bool(rel_flags[top1_idx]),
                "top1_text": chunks[top1_idx]["text"],
            }
        )

    summary: dict[str, float] = {
        "n_queries": float(n_queries),
        "covered_queries": float(covered_queries),
        "mrr": rr_sum / n_queries if n_queries else 0.0,
        f"ndcg@{max_k}": ndcg_sum / n_queries if n_queries else 0.0,
    }
    for k in ks:
        summary[f"recall@{k}"] = 100.0 * recall_hits[k] / n_queries if n_queries else 0.0

    return summary, per_query
