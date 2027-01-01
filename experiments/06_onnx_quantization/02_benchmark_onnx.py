"""Deney 06b: PyTorch FP32 vs ONNX FP32 vs ONNX INT8 (768d & 256d) izole süreç benchmark'ı.

Her backend kendi ayrı Python alt sürecinde çalıştırılır; böylece RAM ölçümleri (RSS / peak)
birbirini kirletmeden gerçek üretim yükünü yansıtır.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import psutil

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.chunkers import chunk_recursive, load_tokenizer
from backend.parsers import parse_docx
from backend.retrieval import is_chunk_relevant

ONNX_DIR = ROOT / ".hf_cache" / "embeddinggemma2_onnx"
EVAL_CONFIG = ROOT / "data" / "eval_questions_multi.json"
OUT_CSV = Path(__file__).with_name("onnx_benchmark_results.csv")
PT_REF_DIR = ONNX_DIR / "_bench_cache"


def _l2_normalize(x: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(x, axis=-1, keepdims=True)
    return x / np.maximum(norms, 1e-12)


def _ndcg_at_k(relevances: list[int], total_relevant: int, k: int) -> float:
    if total_relevant == 0:
        return 0.0
    dcg = sum(rel / math.log2(rank + 2) for rank, rel in enumerate(relevances[:k]) if rel > 0)
    idcg = sum(1.0 / math.log2(rank + 2) for rank in range(min(total_relevant, k)))
    return dcg / idcg if idcg > 0 else 0.0


def _evaluate(chunks: list[dict], q_embs: np.ndarray, d_embs: np.ndarray, questions: list[dict]) -> dict[str, float]:
    scores = q_embs @ d_embs.T
    n_q = len(questions)
    r1 = r3 = r5 = doc1 = 0
    rr_sum = ndcg_sum = 0.0

    for qi, item in enumerate(questions):
        expected_doc = item["expected_doc"]
        evidence = item["expected_evidence"]
        rel_flags = [
            1 if (c["source_doc"] == expected_doc and is_chunk_relevant(c["text"], evidence)) else 0
            for c in chunks
        ]
        total_rel = sum(rel_flags)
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
        "doc_acc_1": round(100.0 * doc1 / n_q, 2),
        "recall_1": round(100.0 * r1 / n_q, 2),
        "recall_3": round(100.0 * r3 / n_q, 2),
        "recall_5": round(100.0 * r5 / n_q, 2),
        "mrr": round(rr_sum / n_q, 4),
        "ndcg_5": round(ndcg_sum / n_q, 4),
    }


def _load_eval_corpus() -> tuple[list[dict], list[str], list[dict]]:
    payload = json.loads(EVAL_CONFIG.read_text(encoding="utf-8"))
    tok = load_tokenizer()
    chunks: list[dict] = []
    for d in payload["documents"]:
        blocks = parse_docx(ROOT / d["path"])
        rec = chunk_recursive(blocks, chunk_size=512, tokenizer=tok)
        for c in rec:
            c["source_doc"] = d["id"]
            c["embed_text"] = f"Belge: {d['label']}\n\n{c['text']}"
            chunks.append(c)
    questions = payload["questions"]
    queries = [q["question"] for q in questions]
    return chunks, queries, questions


def _encode_onnx(
    sess,
    tokenizer,
    texts: list[str],
    prefix: str,
    batch_size: int = 8,
    max_length: int = 512,
) -> np.ndarray:
    prefixed = [f"{prefix}{t}" for t in texts]
    outputs: list[np.ndarray] = []
    for start in range(0, len(prefixed), batch_size):
        batch = prefixed[start : start + batch_size]
        enc = tokenizer(
            batch,
            padding=True,
            truncation=True,
            max_length=max_length,
            return_tensors="np",
        )
        out = sess.run(
            None,
            {
                "input_ids": enc["input_ids"].astype(np.int64),
                "attention_mask": enc["attention_mask"].astype(np.int64),
            },
        )[0]
        outputs.append(out.astype(np.float32))
    return np.vstack(outputs)


def _run_worker(backend: str, num_threads: int = 8) -> dict:
    proc = psutil.Process()
    chunks, queries, questions = _load_eval_corpus()
    doc_texts = [c["embed_text"] for c in chunks]
    total_doc_tokens = sum(c["token_count"] for c in chunks)

    ram_before_mb = proc.memory_info().rss / (1024 * 1024)
    t_load0 = time.perf_counter()

    if backend == "pytorch_fp32":
        from backend.embeddings import Embedder

        embedder = Embedder(max_seq_length=512, num_threads=num_threads)
        load_sec = time.perf_counter() - t_load0
        ram_after_load_mb = proc.memory_info().rss / (1024 * 1024)

        # Isınma
        embedder.embed_queries([queries[0]], batch_size=1)

        t_doc0 = time.perf_counter()
        doc_embs = embedder.embed_documents(doc_texts, batch_size=8)
        doc_sec = time.perf_counter() - t_doc0

        single_times: list[float] = []
        q_list: list[np.ndarray] = []
        for q in queries:
            tq0 = time.perf_counter()
            qe = embedder.embed_queries([q], batch_size=1)
            single_times.append((time.perf_counter() - tq0) * 1000.0)
            q_list.append(qe)
        q_embs = np.vstack(q_list)
        disk_mb = 0.0
    else:
        import onnxruntime as ort
        from transformers import AutoTokenizer

        onnx_file = ONNX_DIR / ("model_fp32.onnx" if backend == "onnx_fp32" else "model_int8.onnx")
        disk_mb = onnx_file.stat().st_size / (1024 * 1024)
        data_file = Path(f"{onnx_file}.data")
        if data_file.exists():
            disk_mb += data_file.stat().st_size / (1024 * 1024)

        tok = AutoTokenizer.from_pretrained("google/embeddinggemma-2", local_files_only=True)
        sess_opts = ort.SessionOptions()
        sess_opts.intra_op_num_threads = num_threads
        sess_opts.inter_op_num_threads = 1
        sess_opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        sess = ort.InferenceSession(
            str(onnx_file),
            sess_options=sess_opts,
            providers=["CPUExecutionProvider"],
        )
        load_sec = time.perf_counter() - t_load0
        ram_after_load_mb = proc.memory_info().rss / (1024 * 1024)

        # Isınma
        _encode_onnx(sess, tok, [queries[0]], prefix="task: search result | query: ", batch_size=1)

        t_doc0 = time.perf_counter()
        doc_embs = _encode_onnx(sess, tok, doc_texts, prefix="title: none | text: ", batch_size=8)
        doc_sec = time.perf_counter() - t_doc0

        single_times = []
        q_list = []
        for q in queries:
            tq0 = time.perf_counter()
            qe = _encode_onnx(sess, tok, [q], prefix="task: search result | query: ", batch_size=1)
            single_times.append((time.perf_counter() - tq0) * 1000.0)
            q_list.append(qe)
        q_embs = np.vstack(q_list)

    mem_info = proc.memory_info()
    peak_mb = getattr(mem_info, "peak_wset", mem_info.rss) / (1024 * 1024)

    PT_REF_DIR.mkdir(parents=True, exist_ok=True)
    if backend == "pytorch_fp32":
        np.save(PT_REF_DIR / "pt_doc_embs.npy", doc_embs)
        np.save(PT_REF_DIR / "pt_q_embs.npy", q_embs)
        cos_vs_pt = 1.0
    else:
        pt_docs = np.load(PT_REF_DIR / "pt_doc_embs.npy")
        pt_qs = np.load(PT_REF_DIR / "pt_q_embs.npy")
        cos_docs = np.sum(pt_docs * doc_embs, axis=-1)
        cos_qs = np.sum(pt_qs * q_embs, axis=-1)
        cos_vs_pt = float(np.mean(np.concatenate([cos_docs, cos_qs])))

    rows = []
    for dim in (768, 256):
        d_use = _l2_normalize(doc_embs[:, :dim]) if dim < 768 else doc_embs
        q_use = _l2_normalize(q_embs[:, :dim]) if dim < 768 else q_embs
        metrics = _evaluate(chunks, q_use, d_use, questions)
        rows.append(
            {
                "backend": backend,
                "dim": dim,
                "disk_mb": round(disk_mb, 1),
                "load_sec": round(load_sec, 2),
                "ram_load_mb": round(ram_after_load_mb, 1),
                "ram_peak_mb": round(peak_mb, 1),
                "doc_58_sec": round(doc_sec, 2),
                "doc_tok_per_sec": round(total_doc_tokens / max(doc_sec, 1e-6), 1),
                "query_med_ms": round(statistics.median(single_times), 1),
                "cos_vs_pt": round(cos_vs_pt, 6),
                **metrics,
            }
        )

    return {"backend": backend, "ram_before_mb": round(ram_before_mb, 1), "rows": rows}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", choices=["pytorch_fp32", "onnx_fp32", "onnx_int8"])
    parser.add_argument("--threads", type=int, default=8)
    args = parser.parse_args()

    if args.worker:
        res = _run_worker(args.worker, num_threads=args.threads)
        print("__JSON_RESULT__" + json.dumps(res, ensure_ascii=False), flush=True)
        return

    all_rows: list[dict] = []
    for backend in ("pytorch_fp32", "onnx_fp32", "onnx_int8"):
        print(f"Çalıştırılıyor (izole süreç): {backend} ...", flush=True)
        proc = subprocess.run(
            [sys.executable, str(Path(__file__)), "--worker", backend, "--threads", str(args.threads)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        if proc.returncode != 0:
            print(f"HATA ({backend}):\n{proc.stdout}\n{proc.stderr}", file=sys.stderr)
            sys.exit(proc.returncode)

        json_line = next(
            (line[len("__JSON_RESULT__") :] for line in proc.stdout.splitlines() if line.startswith("__JSON_RESULT__")),
            None,
        )
        if not json_line:
            print(f"Beklenen JSON çıktısı alınamadı ({backend}):\n{proc.stdout}", file=sys.stderr)
            sys.exit(1)

        data = json.loads(json_line)
        all_rows.extend(data["rows"])

    header = (
        f"{'Backend':<13} | {'Dim':>3} | {'Disk(MB)':>8} | {'Yük(sn)':>7} | "
        f"{'RAM(MB)':>7} | {'Peak(MB)':>8} | {'58Ch(sn)':>8} | {'Tok/sn':>6} | "
        f"{'Q_med(ms)':>9} | {'Cos~PT':>8} | {'R@1':>5} | {'R@5':>5} | {'MRR':>6} | {'nDCG@5':>6}"
    )
    print("\n" + header, flush=True)
    print("-" * len(header), flush=True)
    for r in all_rows:
        print(
            f"{r['backend']:<13} | {r['dim']:>3} | {r['disk_mb']:>8.1f} | {r['load_sec']:>7.2f} | "
            f"{r['ram_load_mb']:>7.1f} | {r['ram_peak_mb']:>8.1f} | {r['doc_58_sec']:>8.2f} | {r['doc_tok_per_sec']:>6.1f} | "
            f"{r['query_med_ms']:>9.1f} | {r['cos_vs_pt']:>8.6f} | {r['recall_1']:>4.1f}% | {r['recall_5']:>4.1f}% | "
            f"{r['mrr']:>6.4f} | {r['ndcg_5']:>6.4f}",
            flush=True,
        )

    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        writer.writeheader()
        writer.writerows(all_rows)
    print(f"\nSonuçlar kaydedildi: {OUT_CSV}", flush=True)


if __name__ == "__main__":
    main()
