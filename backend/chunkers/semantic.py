"""Anlamsal (semantic) chunker: cümle embedding benzerliği düşüşlerinden bölme (Aşama 5)."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer
    from transformers import PreTrainedTokenizerBase

from backend.embeddings import load_embedding_model

from .fixed_size import chunk_fixed_size, load_tokenizer


_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def _count_tokens(text: str, tokenizer: PreTrainedTokenizerBase) -> int:
    if not text:
        return 0
    return len(tokenizer.encode(text, add_special_tokens=False))


def _blocks_to_units(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Parser bloklarını cümle ve tablo satırı düzeyinde anlamsal birimlere böler."""
    units: list[dict[str, Any]] = []
    for block in blocks:
        btype = block["type"]
        bsection = list(block.get("section_path", []))
        btext = block["text"].strip()
        if not btext:
            continue

        if btype == "heading":
            units.append({"text": btext, "type": btype, "section_path": bsection})
        elif btype == "table":
            for line in btext.splitlines():
                line = line.strip()
                if line:
                    units.append({"text": line, "type": btype, "section_path": bsection})
        else:
            prefix = "- " if btype == "list_item" else ""
            sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(btext) if s.strip()]
            for i, sent in enumerate(sentences):
                units.append(
                    {
                        "text": f"{prefix}{sent}" if i == 0 else sent,
                        "type": btype,
                        "section_path": bsection,
                    }
                )
    return units


def chunk_semantic(
    blocks: list[dict[str, Any]],
    min_tokens: int = 100,
    max_tokens: int = 512,
    breakpoint_percentile: float = 20.0,
    similarity_threshold: float | None = None,
    model: SentenceTransformer | None = None,
    tokenizer: PreTrainedTokenizerBase | None = None,
    batch_size: int = 16,
) -> tuple[list[dict[str, Any]], dict[str, float]]:
    """Ardışık cümlelerin embedding benzerliği düşüşlerine göre chunk oluşturur.

    Args:
        blocks: parse_docx() çıktısı.
        min_tokens: Yeni chunk açmadan önce mevcut chunk'ta olması gereken min token.
        max_tokens: Tek bir chunk'ın aşamayacağı maksimum token sınırı.
        breakpoint_percentile: similarity_threshold verilmezse benzerlik dağılımında
            bölme eşiği olarak kullanılacak alt yüzdelik (ör. 20.0 = en düşük %20).
        similarity_threshold: İsteğe bağlı sabit kosinüs benzerliği eşiği.
        model: Önceden yüklenmiş SentenceTransformer modeli.
        tokenizer: Önceden yüklenmiş tokenizer.
        batch_size: Cümle embedding batch boyutu.

    Returns:
        (chunks, stats) ikilisi. stats benzerlik dağılım özetini içerir.
    """
    if min_tokens < 0 or max_tokens <= 0 or min_tokens >= max_tokens:
        raise ValueError(f"Geçersiz sınırlar: min_tokens={min_tokens}, max_tokens={max_tokens}")

    units = _blocks_to_units(blocks)
    if not units:
        return [], {}

    emb_model = model if model is not None else load_embedding_model()
    tok = tokenizer if tokenizer is not None else load_tokenizer()

    unit_texts = [u["text"] for u in units]
    embs = emb_model.encode(
        unit_texts,
        prompt_name="Document",
        normalize_embeddings=True,
        batch_size=batch_size,
        show_progress_bar=False,
        convert_to_numpy=True,
    )

    # Ardışık birimler arası kosinüs benzerliği (vektörler L2-normalize -> dot product)
    if len(embs) > 1:
        sims = np.sum(embs[:-1] * embs[1:], axis=1)
        threshold = (
            float(similarity_threshold)
            if similarity_threshold is not None
            else float(np.percentile(sims, breakpoint_percentile))
        )
        stats = {
            "unit_count": float(len(units)),
            "sim_min": float(np.min(sims)),
            "sim_mean": float(np.mean(sims)),
            "sim_median": float(np.median(sims)),
            "sim_max": float(np.max(sims)),
            "threshold": threshold,
        }
    else:
        sims = np.array([], dtype=np.float32)
        threshold = 0.0
        stats = {"unit_count": float(len(units)), "threshold": 0.0}

    chunks: list[dict[str, Any]] = []
    buf_units: list[dict[str, Any]] = []
    pending_boundary_sim: float | None = None

    def flush(next_boundary_sim: float | None = None) -> None:
        nonlocal buf_units, pending_boundary_sim
        if not buf_units:
            return
        combined = "\n".join(u["text"] for u in buf_units).strip()
        if combined:
            # Chunk içinde geçen ilk dolu section_path'i (yoksa sonuncuyu) al
            section_path: list[str] = []
            for u in buf_units:
                if u["section_path"]:
                    section_path = list(u["section_path"])
                    break
            chunks.append(
                {
                    "chunk_id": len(chunks),
                    "text": combined,
                    "token_count": _count_tokens(combined, tok),
                    "section_path": section_path,
                    "unit_count": len(buf_units),
                    "boundary_similarity": pending_boundary_sim,
                }
            )
        buf_units = []
        pending_boundary_sim = next_boundary_sim

    for i, unit in enumerate(units):
        unit_text = unit["text"]

        # Tek birim bile max_tokens'ı aşıyorsa önce tamponu kapatıp token bazlı böl
        if _count_tokens(unit_text, tok) > max_tokens:
            flush()
            sub_chunks = chunk_fixed_size(unit_text, chunk_size=max_tokens, overlap=0, tokenizer=tok)
            for sc in sub_chunks:
                chunks.append(
                    {
                        "chunk_id": len(chunks),
                        "text": sc["text"],
                        "token_count": sc["token_count"],
                        "section_path": list(unit["section_path"]),
                        "unit_count": 1,
                        "boundary_similarity": None,
                    }
                )
            continue

        if not buf_units:
            buf_units.append(unit)
            continue

        current_text = "\n".join(u["text"] for u in buf_units)
        current_tokens = _count_tokens(current_text, tok)
        candidate_tokens = _count_tokens(current_text + "\n" + unit_text, tok)
        sim_with_prev = float(sims[i - 1])

        exceeds_max = candidate_tokens > max_tokens
        semantic_drop = sim_with_prev < threshold and current_tokens >= min_tokens

        if exceeds_max or semantic_drop:
            flush(next_boundary_sim=round(sim_with_prev, 4))
            buf_units.append(unit)
        else:
            buf_units.append(unit)

    flush()

    # Son chunk min_tokens altındaysa ve önceki chunk'la sığıyorsa birleştir
    if len(chunks) >= 2 and chunks[-1]["token_count"] < min_tokens:
        merged_text = chunks[-2]["text"] + "\n" + chunks[-1]["text"]
        merged_tokens = _count_tokens(merged_text, tok)
        if merged_tokens <= max_tokens:
            chunks[-2]["text"] = merged_text
            chunks[-2]["token_count"] = merged_tokens
            chunks[-2]["unit_count"] += chunks[-1]["unit_count"]
            chunks.pop()

    return chunks, stats
