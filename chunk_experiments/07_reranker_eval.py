"""Deney 07: İki aşamalı retrieval (Retrieve -> Rerank) karşılaştırması.

Aşama 1 (Bi-Encoder): EmbeddingGemma-2 + E5_doc (overlap=128) ile her soru için Top-15 aday seçilir.
Aşama 2 (Cross-Encoder): İki yerel reranker modeli bu 15 adayı yeniden sıralar:
  - cross-encoder/mmarco-mMiniLMv2-L12-H384-v1  (hafif, hidden=384)
  - Alibaba-NLP/gte-multilingual-reranker-base  (güçlü, hidden=768)

8 GB RAM'de şişme olmaması için Aşama 1 bitince Embedder bellekten silinir,
ardından iki reranker sırayla yüklenip temizlenir.
"""

from __future__ import annotations

import csv
import gc
import json
import math
import statistics
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import psutil
import torch
from sentence_transformers import CrossEncoder

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.chunkers import chunk_recursive, load_tokenizer
from backend.embeddings import Embedder
from backend.parsers import parse_docx
from backend.retrieval import is_chunk_relevant

MULTI_CONFIG = ROOT / "data" / "eval_questions_multi.json"
SINGLE_DOC = ROOT / "data" / "AppAnalyzer_Kontrol_1_5.docx"
SINGLE_QUESTIONS = ROOT / "data" / "eval_questions.json"
OUT_CSV = Path(__file__).parent / "results" / "reranker_eval_summary.csv"

CHUNK_SIZE = 512
OVERLAP = 128
CANDIDATE_K = 15
NUM_THREADS = 8

RERANKER_MODELS: list[tuple[str, str]] = [
    ("mmarco_minilm", "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"),
    ("gte_multilingual", "Alibaba-NLP/gte-multilingual-reranker-base"),
]


def _ndcg_at_k(relevances: list[int], total_relevant: int, k: int = 5) -> float:
    if total_relevant == 0:
        return 0.0
    dcg = sum(rel / math.log2(rank + 2) for rank, rel in enumerate(relevances[:k]) if rel > 0)
    idcg = sum(1.0 / math.log2(rank + 2) for rank in range(min(total_relevant, k)))
    return dcg / idcg if idcg > 0 else 0.0


def _build_datasets() -> dict[str, dict[str, Any]]:
    """Hem 5 çoklu belge hem tek büyük belge havuzunu overlap=128 ile hazırlar."""
    tok = load_tokenizer()
    datasets: dict[str, dict[str, Any]] = {}

    # 1) Çoklu belge (5 DOCX, 20 soru)
    multi_payload = json.loads(MULTI_CONFIG.read_text(encoding="utf-8"))
    multi_chunks: list[dict[str, Any]] = []
    for d in multi_payload["documents"]:
        blocks = parse_docx(ROOT / d["path"])
        rec = chunk_recursive(blocks, chunk_size=CHUNK_SIZE, overlap=OVERLAP, tokenizer=tok)
        for c in rec:
            c["source_doc"] = d["id"]
            c["embed_text"] = f"Belge: {d['label']}\n\n{c['text']}"
            multi_chunks.append(c)

    datasets["multi_doc_5"] = {
        "chunks": multi_chunks,
        "questions": multi_payload["questions"],
        "is_multi": True,
    }

    # 2) Tek büyük belge (AppAnalyzer_Kontrol_1_5.docx, 15 soru)
    if SINGLE_DOC.exists() and SINGLE_QUESTIONS.exists():
        single_blocks = parse_docx(SINGLE_DOC)
        single_chunks = chunk_recursive(single_blocks, chunk_size=CHUNK_SIZE, overlap=OVERLAP, tokenizer=tok)
        for c in single_chunks:
            c["source_doc"] = "single"
            c["embed_text"] = f"Belge: AppAnalyzer Kontrol 1-5\n\n{c['text']}"

        datasets["single_large_doc"] = {
            "chunks": single_chunks,
            "questions": json.loads(SINGLE_QUESTIONS.read_text(encoding="utf-8")),
            "is_multi": False,
        }

    return datasets


def _evaluate_rankings(
    chunks: list[dict[str, Any]],
    ranked_lists: list[list[int]],
    questions: list[dict[str, Any]],
    is_multi: bool,
) -> tuple[dict[str, float], list[dict[str, Any]]]:
    """Verilen sıralama listeleri (hem baseline hem reranker) için ortak metrik hesaplar."""
    n_q = len(questions)
    r1 = r3 = r5 = doc1 = 0
    rr_sum = ndcg_sum = 0.0
    per_q: list[dict[str, Any]] = []

    for qi, item in enumerate(questions):
        evidence = item["expected_evidence"]
        match_all = item.get("match_all", True)
        expected_doc = item.get("expected_doc")

        rel_flags = [
            1
            if (
                (not is_multi or c["source_doc"] == expected_doc)
                and is_chunk_relevant(c["text"], evidence, match_all=match_all)
            )
            else 0
            for c in chunks
        ]
        total_rel = sum(rel_flags)

        ranked = ranked_lists[qi]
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

        top1 = chunks[ranked[0]]
        if not is_multi or top1["source_doc"] == expected_doc:
            doc1 += 1

        ndcg_sum += _ndcg_at_k(ranked_rels, total_rel, k=5)
        per_q.append(
            {
                "id": item["id"],
                "first_hit": first_hit,
                "top1_ok": bool(ranked_rels[0] == 1),
            }
        )

    metrics = {
        "belge_isabet_1": round(100.0 * doc1 / n_q, 2),
        "recall_1": round(100.0 * r1 / n_q, 2),
        "recall_3": round(100.0 * r3 / n_q, 2),
        "recall_5": round(100.0 * r5 / n_q, 2),
        "mrr": round(rr_sum / n_q, 4),
        "ndcg_5": round(ndcg_sum / n_q, 4),
    }
    return metrics, per_q


def _run_stage1_bi_encoder(
    datasets: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Aşama 1: EmbeddingGemma-2 ile tüm aday sıralamalarını üretir ve RAM'i geri bırakır."""
    print("Aşama 1: EmbeddingGemma-2 ile baseline ve Top-15 adaylar hesaplanıyor...", flush=True)
    embedder = Embedder(max_seq_length=CHUNK_SIZE, num_threads=NUM_THREADS)
    stage1: dict[str, dict[str, Any]] = {}

    for set_name, ds in datasets.items():
        chunks = ds["chunks"]
        queries = [q["question"] for q in ds["questions"]]

        t0 = time.perf_counter()
        d_embs = embedder.embed_documents([c["embed_text"] for c in chunks], batch_size=8)
        q_embs = embedder.embed_queries(queries, batch_size=16)
        elapsed = time.perf_counter() - t0

        scores = q_embs @ d_embs.T
        full_ranked = [[int(i) for i in np.argsort(-scores[qi])] for qi in range(len(queries))]
        top_candidates = [ranked[:CANDIDATE_K] for ranked in full_ranked]
        tail_rest = [ranked[CANDIDATE_K:] for ranked in full_ranked]

        metrics, per_q = _evaluate_rankings(chunks, full_ranked, ds["questions"], ds["is_multi"])
        stage1[set_name] = {
            "full_ranked": full_ranked,
            "candidates": top_candidates,
            "tail": tail_rest,
            "baseline_metrics": metrics,
            "baseline_per_q": per_q,
        }
        print(
            f"  [{set_name}] Baseline hazır ({elapsed:.1f} sn) | "
            f"R@1={metrics['recall_1']:.1f}% | R@5={metrics['recall_5']:.1f}% | MRR={metrics['mrr']:.4f}",
            flush=True,
        )

    del embedder
    gc.collect()
    return stage1


def _run_stage2_reranker(
    short_name: str,
    model_id: str,
    datasets: dict[str, dict[str, Any]],
    stage1: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """Aşama 2: Tek bir Cross-Encoder ile Top-15 adayları yeniden sıralar, süre ve RAM ölçer."""
    proc = psutil.Process()
    ram_before = proc.memory_info().rss / (1024 * 1024)

    print(f"\nAşama 2: Reranker yükleniyor -> {short_name} ({model_id})...", flush=True)
    torch.set_num_threads(NUM_THREADS)
    t_load = time.perf_counter()
    ce = CrossEncoder(
        model_id,
        max_length=512,
        model_kwargs={"dtype": torch.float32},
        local_files_only=True,
    )
    load_sec = time.perf_counter() - t_load
    ram_after = proc.memory_info().rss / (1024 * 1024)
    ram_delta = max(0.0, ram_after - ram_before)
    print(f"  Yüklendi ({load_sec:.1f} sn) | Süreç RAM: {ram_after:.0f} MB (+{ram_delta:.0f} MB)", flush=True)

    # 1 ısınma çağrısı (ilk CPU thread başlatma maliyetini ölçümden ayırmak için)
    ce.predict([("ısınma sorusu", "ısınma metni")], batch_size=1, show_progress_bar=False)

    rows: list[dict[str, Any]] = []
    per_q_map: dict[str, list[dict[str, Any]]] = {}

    for set_name, ds in datasets.items():
        chunks = ds["chunks"]
        questions = ds["questions"]
        cands_per_q = stage1[set_name]["candidates"]
        tails_per_q = stage1[set_name]["tail"]

        reranked_lists: list[list[int]] = []
        latencies_ms: list[float] = []

        for qi, item in enumerate(questions):
            cand_indices = cands_per_q[qi]
            pairs = [(item["question"], chunks[idx]["embed_text"]) for idx in cand_indices]

            t0 = time.perf_counter()
            scores = ce.predict(pairs, batch_size=8, show_progress_bar=False)
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)

            order = np.argsort(-np.asarray(scores, dtype=np.float64))
            reordered_cands = [cand_indices[int(pos)] for pos in order]
            reranked_lists.append(reordered_cands + tails_per_q[qi])

        metrics, per_q = _evaluate_rankings(chunks, reranked_lists, questions, ds["is_multi"])
        per_q_map[set_name] = per_q

        med_ms = statistics.median(latencies_ms)
        avg_ms = statistics.mean(latencies_ms)
        rows.append(
            {
                "set": set_name,
                "model": short_name,
                "candidate_k": CANDIDATE_K,
                "load_sec": round(load_sec, 2),
                "ram_delta_mb": round(ram_delta, 1),
                "rerank_med_ms": round(med_ms, 1),
                "rerank_avg_ms": round(avg_ms, 1),
                **metrics,
            }
        )

    del ce
    gc.collect()
    return rows, per_q_map


def main() -> None:
    datasets = _build_datasets()
    stage1 = _run_stage1_bi_encoder(datasets)

    all_rows: list[dict[str, Any]] = []
    for set_name, s1 in stage1.items():
        all_rows.append(
            {
                "set": set_name,
                "model": "baseline_e5_ov128",
                "candidate_k": CANDIDATE_K,
                "load_sec": 0.0,
                "ram_delta_mb": 0.0,
                "rerank_med_ms": 0.0,
                "rerank_avg_ms": 0.0,
                **s1["baseline_metrics"],
            }
        )

    per_model_details: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for short_name, model_id in RERANKER_MODELS:
        model_rows, per_q_map = _run_stage2_reranker(short_name, model_id, datasets, stage1)
        all_rows.extend(model_rows)
        per_model_details[short_name] = per_q_map

    # Özet tabloyu veri seti bazında yazdır
    header = (
        f"{'Model':<18} | {'RAM(+MB)':>8} | {'Med(ms)':>8} | {'Ort(ms)':>8} | "
        f"{'Belge@1':>7} | {'R@1':>6} | {'R@3':>6} | {'R@5':>6} | {'MRR':>6} | {'nDCG@5':>6}"
    )
    for set_name in datasets:
        print(f"\n=== {set_name} (overlap={OVERLAP}, candidate_k={CANDIDATE_K}) ===", flush=True)
        print(header, flush=True)
        print("-" * len(header), flush=True)
        for r in [row for row in all_rows if row["set"] == set_name]:
            print(
                f"{r['model']:<18} | {r['ram_delta_mb']:>8.1f} | {r['rerank_med_ms']:>8.1f} | {r['rerank_avg_ms']:>8.1f} | "
                f"{r['belge_isabet_1']:>6.1f}% | {r['recall_1']:>5.1f}% | {r['recall_3']:>5.1f}% | "
                f"{r['recall_5']:>5.1f}% | {r['mrr']:>6.4f} | {r['ndcg_5']:>6.4f}",
                flush=True,
            )

        # Baseline'a göre Top-1 kazanılan / kaybedilen soruları özetle
        base_map = {q["id"]: q for q in stage1[set_name]["baseline_per_q"]}
        for short_name, _ in RERANKER_MODELS:
            cur_map = {q["id"]: q for q in per_model_details[short_name][set_name]}
            gained = [qid for qid, cur in cur_map.items() if cur["top1_ok"] and not base_map[qid]["top1_ok"]]
            lost = [qid for qid, cur in cur_map.items() if not cur["top1_ok"] and base_map[qid]["top1_ok"]]
            print(f"  [{short_name}] Top-1 kazanılan: {gained or 'Yok'} | kaybedilen: {lost or 'Yok'}", flush=True)

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        writer.writeheader()
        writer.writerows(all_rows)
    print(f"\nSonuçlar kaydedildi: {OUT_CSV}", flush=True)


if __name__ == "__main__":
    main()
