"""Ortak embedding katmanı: google/embeddinggemma-2 (Aşama 6)."""

from __future__ import annotations

import numpy as np
import torch
from sentence_transformers import SentenceTransformer

DEFAULT_MODEL_NAME = "google/embeddinggemma-2"


def load_embedding_model(
    model_name: str = DEFAULT_MODEL_NAME,
    local_files_only: bool = True,
    max_seq_length: int = 512,
    num_threads: int = 8,
    truncate_dim: int | None = None,
) -> SentenceTransformer:
    """EmbeddingGemma-2 modelini yalnızca metin modunda (float32) yükler."""
    torch.set_num_threads(num_threads)
    kwargs: dict = {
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
    """Belge ve sorgu embedding üretimini tek merkezde yöneten yardımcı sınıf."""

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
