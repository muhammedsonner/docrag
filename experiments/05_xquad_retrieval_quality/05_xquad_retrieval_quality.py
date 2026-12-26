import csv
import time
from pathlib import Path

import numpy as np
import torch
from datasets import load_dataset
from sentence_transformers import SentenceTransformer


MODEL_NAME = "google/embeddinggemma-2"
DIMS = (768, 512, 256, 128)
OUTPUT_CSV = Path(__file__).with_name("xquad_retrieval_results.csv")


def l2_normalize(vectors: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors, axis=-1, keepdims=True)
    return vectors / np.maximum(norms, 1e-12)


def evaluate(q_embs: np.ndarray, d_embs: np.ndarray, gold_indices: np.ndarray) -> dict:
    scores = q_embs @ d_embs.T  # (n_queries, n_docs)
    n_queries = scores.shape[0]

    top1 = 0
    top3 = 0
    top5 = 0
    rr_sum = 0.0
    margins = []

    for i in range(n_queries):
        row = scores[i]
        gold = gold_indices[i]
        gold_score = row[gold]

        # Sıralama: gold_score'dan büyük skorların sayısı + 1 (1-indexed)
        rank = int(np.sum(row > gold_score)) + 1
        if rank == 1:
            top1 += 1
        if rank <= 3:
            top3 += 1
        if rank <= 5:
            top5 += 1
        rr_sum += 1.0 / rank

        # En iyi yanlış dokümanla arasındaki marj
        other_scores = np.delete(row, gold)
        margins.append(float(gold_score - np.max(other_scores)))

    return {
        "top1_count": top1,
        "top1_pct": 100.0 * top1 / n_queries,
        "top3_pct": 100.0 * top3 / n_queries,
        "top5_pct": 100.0 * top5 / n_queries,
        "mrr": rr_sum / n_queries,
        "avg_margin": float(np.mean(margins)),
    }


def main() -> None:
    torch.set_num_threads(8)

    ds = load_dataset("google/xquad", "xquad.tr", split="validation")
    paragraphs = sorted(set(ds["context"]))
    doc_to_idx = {p: idx for idx, p in enumerate(paragraphs)}

    questions = list(ds["question"])
    gold_indices = np.array([doc_to_idx[c] for c in ds["context"]], dtype=np.int64)

    print(f"XQuAD-tr yüklendi: {len(paragraphs)} benzersiz paragraf, {len(questions)} soru")

    model = SentenceTransformer(
        MODEL_NAME,
        config_kwargs={"vision_config": None, "audio_config": None},
        model_kwargs={"dtype": torch.float32},
        local_files_only=True,
    )
    model.max_seq_length = 512

    t0 = time.perf_counter()
    doc_embs_full = model.encode(
        paragraphs,
        prompt_name="Document",
        batch_size=8,
        show_progress_bar=True,
        convert_to_numpy=True,
    )
    doc_time = time.perf_counter() - t0

    t0 = time.perf_counter()
    q_embs_full = model.encode(
        questions,
        prompt_name="SearchQuery",
        batch_size=32,
        show_progress_bar=True,
        convert_to_numpy=True,
    )
    q_time = time.perf_counter() - t0

    print(f"\nEncode süreleri -> Paragraflar: {doc_time:.1f} sn | Sorular: {q_time:.1f} sn\n")
    print(f"{'Boyut':>6} | {'Top-1':>14} | {'Top-3':>7} | {'Top-5':>7} | {'MRR':>7} | {'Ort. Marj':>9}")
    print("-" * 66)

    rows = []
    for dim in DIMS:
        d_embs = l2_normalize(doc_embs_full[:, :dim])
        q_embs = l2_normalize(q_embs_full[:, :dim])
        m = evaluate(q_embs, d_embs, gold_indices)
        print(
            f"{dim:>6} | {m['top1_count']:>4}/{len(questions)} ({m['top1_pct']:5.2f}%) | "
            f"{m['top3_pct']:6.2f}% | {m['top5_pct']:6.2f}% | {m['mrr']:7.4f} | {m['avg_margin']:+9.4f}"
        )
        rows.append(
            {
                "dim": dim,
                "n_docs": len(paragraphs),
                "n_queries": len(questions),
                "top1_count": m["top1_count"],
                "top1_pct": round(m["top1_pct"], 2),
                "top3_pct": round(m["top3_pct"], 2),
                "top5_pct": round(m["top5_pct"], 2),
                "mrr": round(m["mrr"], 4),
                "avg_margin": round(m["avg_margin"], 4),
                "doc_encode_sec": round(doc_time, 1),
                "query_encode_sec": round(q_time, 1),
            }
        )

    with OUTPUT_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nSonuçlar kaydedildi: {OUTPUT_CSV}")


if __name__ == "__main__":
    main()
