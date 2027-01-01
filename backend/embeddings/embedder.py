"""Ortak embedding katmanı: yerel EmbeddingGemma-2 veya Google Gemini Embedding API."""

from __future__ import annotations

import time
from typing import Any

import numpy as np

DEFAULT_MODEL_NAME = "google/embeddinggemma-2"
DEFAULT_GOOGLE_EMBEDDING_MODEL = "gemini-embedding-001"


def _l2_normalize(vectors: np.ndarray) -> np.ndarray:
    """Satır bazlı güvenli L2 normalizasyonu uygular (Matryoshka kırpmasında zorunlu)."""
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms = np.where(norms == 0.0, 1.0, norms)
    return (vectors / norms).astype(np.float32, copy=False)


def load_embedding_model(
    model_name: str = DEFAULT_MODEL_NAME,
    local_files_only: bool = True,
    max_seq_length: int = 512,
    num_threads: int = 8,
    truncate_dim: int | None = None,
) -> Any:
    """EmbeddingGemma-2 modelini yalnızca metin modunda (float32) yükler."""
    import torch
    from sentence_transformers import SentenceTransformer

    torch.set_num_threads(num_threads)
    kwargs: dict[str, Any] = {
        "config_kwargs": {"vision_config": None, "audio_config": None},
        "model_kwargs": {"dtype": torch.float32},
        "local_files_only": local_files_only,
    }
    if truncate_dim is not None:
        kwargs["truncate_dim"] = truncate_dim

    model = SentenceTransformer(model_name, **kwargs)
    model.max_seq_length = max_seq_length
    return model


class Embedder:
    """Yerel SentenceTransformer (EmbeddingGemma-2) embedding üreticisi."""

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL_NAME,
        local_files_only: bool = True,
        max_seq_length: int = 512,
        num_threads: int = 8,
        truncate_dim: int | None = None,
    ) -> None:
        self.model_name = model_name
        self.max_seq_length = max_seq_length
        self.truncate_dim = truncate_dim
        self.model = load_embedding_model(
            model_name=model_name,
            local_files_only=local_files_only,
            max_seq_length=max_seq_length,
            num_threads=num_threads,
            truncate_dim=truncate_dim,
        )

    def embed_documents(
        self,
        texts: list[str],
        batch_size: int = 8,
        show_progress_bar: bool = False,
    ) -> np.ndarray:
        """Doküman/chunk metinlerini Document öneki ve L2 normalizasyonuyla embed eder."""
        return self.model.encode(
            texts,
            prompt_name="Document",
            normalize_embeddings=True,
            batch_size=batch_size,
            show_progress_bar=show_progress_bar,
            convert_to_numpy=True,
        )

    def embed_queries(
        self,
        queries: list[str],
        batch_size: int = 16,
        show_progress_bar: bool = False,
    ) -> np.ndarray:
        """Sorgu metinlerini SearchQuery öneki ve L2 normalizasyonuyla embed eder."""
        return self.model.encode(
            queries,
            prompt_name="SearchQuery",
            normalize_embeddings=True,
            batch_size=batch_size,
            show_progress_bar=show_progress_bar,
            convert_to_numpy=True,
        )


class GoogleEmbedder:
    """Google Gemini Embedding API (gemini-embedding-001, 768d Matryoshka + L2 norm) istemcisi."""

    def __init__(
        self,
        api_key: str,
        model_name: str = DEFAULT_GOOGLE_EMBEDDING_MODEL,
        output_dim: int = 768,
    ) -> None:
        clean_key = api_key.strip()
        if not clean_key:
            raise ValueError("EMBEDDING_PROVIDER=google için GEMINI_API_KEY tanımlı olmalıdır.")

        from google import genai

        self.model_name = model_name
        self.output_dim = output_dim
        self.client = genai.Client(api_key=clean_key)

    def _embed_batch(
        self,
        texts: list[str],
        task_type: str,
        batch_size: int = 100,
    ) -> np.ndarray:
        if not texts:
            return np.empty((0, self.output_dim), dtype=np.float32)

        from google.genai import types

        all_vecs: list[list[float]] = []
        config = types.EmbedContentConfig(
            task_type=task_type,
            output_dimensionality=self.output_dim,
        )
        # Google batchEmbedContents tek istekte 100 metne kadar kabul eder (RPM tasarrufu)
        effective_batch = min(100, max(1, batch_size))

        for i in range(0, len(texts), effective_batch):
            if i > 0:
                time.sleep(0.6)
            batch = [t if t and t.strip() else " " for t in texts[i : i + effective_batch]]

            response = None
            last_exc: Exception | None = None
            for attempt, delay in enumerate((3.0, 8.0, 16.0)):
                try:
                    response = self.client.models.embed_content(
                        model=self.model_name,
                        contents=batch,
                        config=config,
                    )
                    break
                except Exception as exc:
                    last_exc = exc
                    err_low = str(exc).lower()
                    is_429 = "429" in err_low or "resource_exhausted" in err_low or "quota" in err_low
                    if not is_429 or attempt == 2:
                        raise
                    time.sleep(delay)

            if response is None:
                raise RuntimeError(f"Google Embedding başarısız oldu: {last_exc}")

            for emb in response.embeddings:
                all_vecs.append(emb.values)

        arr = np.asarray(all_vecs, dtype=np.float32)
        return _l2_normalize(arr)

    def embed_documents(
        self,
        texts: list[str],
        batch_size: int = 100,
        show_progress_bar: bool = False,
    ) -> np.ndarray:
        _ = show_progress_bar
        # Dışarıdan lokal CPU için küçük batch_size (örn. 8) verilse bile API'de 100'lük paketle gönder
        return self._embed_batch(
            texts,
            task_type="RETRIEVAL_DOCUMENT",
            batch_size=max(batch_size, 100),
        )

    def embed_queries(
        self,
        queries: list[str],
        batch_size: int = 100,
        show_progress_bar: bool = False,
    ) -> np.ndarray:
        _ = show_progress_bar
        return self._embed_batch(
            queries,
            task_type="RETRIEVAL_QUERY",
            batch_size=max(batch_size, 100),
        )
