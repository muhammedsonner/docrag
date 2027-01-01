"""Token bazlı sabit boyutlu (fixed-size) ve overlap destekli chunker (Aşama 2 & 3)."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from transformers import PreTrainedTokenizerBase


DEFAULT_MODEL_NAME = "google/embeddinggemma-2"

_SIMPLE_TOKEN_RE = re.compile(r"\S+")


class SimpleWordTokenizer:
    """Bulut (transformers olmadan) ortamlar için hafif, deterministik token yaklaştırıcısı."""

    def encode(self, text: str, add_special_tokens: bool = False) -> list[str]:
        _ = add_special_tokens
        if not text:
            return []
        pieces: list[str] = []
        for word in _SIMPLE_TOKEN_RE.findall(text):
            # Türkçe uzun ekli kelimeler ~4-5 karakterde bir alt-token olur
            if len(word) <= 6:
                pieces.append(word)
            else:
                for i in range(0, len(word), 5):
                    pieces.append(word[i : i + 5])
        return pieces

    def decode(self, tokens: list[str], skip_special_tokens: bool = True) -> str:
        _ = skip_special_tokens
        return " ".join(str(t) for t in tokens)


def load_tokenizer(
    model_name: str = DEFAULT_MODEL_NAME,
    local_files_only: bool = True,
    use_simple: bool = False,
) -> Any:
    """Embedding modeliyle uyumlu tokenizer'ı (veya bulutta hafif yaklaştırıcıyı) yükler."""
    if use_simple:
        return SimpleWordTokenizer()
    try:
        from transformers import AutoTokenizer

        return AutoTokenizer.from_pretrained(model_name, local_files_only=local_files_only)
    except ImportError:
        return SimpleWordTokenizer()


def chunk_fixed_size(
    text: str,
    chunk_size: int = 512,
    overlap: int = 0,
    tokenizer: Any = None,
) -> list[dict[str, Any]]:
    """Metni EmbeddingGemma tokenizer ile sabit token boyutunda parçalara ayırır.

    Args:
        text: Parçalanacak tam metin.
        chunk_size: Her chunk'ın maksimum token sayısı (özel token'lar hariç).
        overlap: Ardışık chunk'lar arasında tekrarlanacak token sayısı.
        tokenizer: Önceden yüklenmiş tokenizer (verilmezse varsayılan yüklenir).

    Returns:
        Her biri chunk_id, text, token_count, start_token, end_token ve
        overlap_with_prev alanlarını içeren sözlük listesi.
    """
    if chunk_size <= 0:
        raise ValueError(f"chunk_size pozitif olmalı, verilen: {chunk_size}")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            f"overlap [0, chunk_size) aralığında olmalı, verilen: {overlap} (chunk_size={chunk_size})"
        )

    cleaned = text.strip()
    if not cleaned:
        return []

    tok = tokenizer if tokenizer is not None else load_tokenizer()
    token_ids: list[int] = tok.encode(cleaned, add_special_tokens=False)
    total_tokens = len(token_ids)

    step = chunk_size - overlap
    chunks: list[dict[str, Any]] = []
    start = 0

    while start < total_tokens:
        end = min(start + chunk_size, total_tokens)
        slice_ids = token_ids[start:end]
        chunk_text = tok.decode(slice_ids, skip_special_tokens=True).strip()

        prev_end = chunks[-1]["end_token"] if chunks else 0
        actual_overlap = max(0, prev_end - start) if chunks else 0

        chunks.append(
            {
                "chunk_id": len(chunks),
                "text": chunk_text,
                "token_count": len(slice_ids),
                "start_token": start,
                "end_token": end,
                "overlap_with_prev": actual_overlap,
            }
        )

        if end >= total_tokens:
            break
        start += step

    return chunks
