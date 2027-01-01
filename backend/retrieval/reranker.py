"""Cross-Encoder yeniden sıralama (reranker) katmanı."""

from __future__ import annotations

from typing import Any

import numpy as np

DEFAULT_RERANKER_MODEL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"


class Reranker:
  """İlk aşamadan gelen aday chunk'ları Cross-Encoder ile yeniden sıralar."""

  def __init__(
    self,
    model_name: str = DEFAULT_RERANKER_MODEL,
    max_length: int = 512,
    num_threads: int = 8,
    batch_size: int = 8,
    local_files_only: bool = True,
  ) -> None:
    import torch
    from sentence_transformers import CrossEncoder

    torch.set_num_threads(num_threads)
    self.model_name = model_name
    self.batch_size = batch_size
    self.model = CrossEncoder(
      model_name,
      max_length=max_length,
      model_kwargs={"dtype": torch.float32},
      local_files_only=local_files_only,
    )

  def rerank(
    self,
    query: str,
    hits: list[dict[str, Any]],
    top_k: int = 5,
    batch_size: int | None = None,
  ) -> list[dict[str, Any]]:
    """Aday listesini soru-metin uyumluluğuna göre sıralayıp ilk top_k kaydı döner."""
    if not hits:
      return []

    pairs = [
      (query, f"Belge: {h.get('document_title', '')}\n\n{h['text']}")
      for h in hits
    ]

    effective_batch = batch_size if batch_size is not None else self.batch_size
    scores = self.model.predict(pairs, batch_size=effective_batch, show_progress_bar=False)
    order = np.argsort(-np.asarray(scores, dtype=np.float64))

    reranked: list[dict[str, Any]] = []
    for idx in order[:top_k]:
      item = dict(hits[int(idx)])
      item["rerank_score"] = float(scores[int(idx)])
      reranked.append(item)

    return reranked
