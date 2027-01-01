"""Belge  yükleme (ingest) ve pgvector tabanlı anlamsal arama servisi."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from uuid import UUID

import mimetypes

from backend.chunkers import chunk_recursive, load_tokenizer
from backend.config import settings
from backend.db import get_document_by_hash, insert_document_with_chunks, search_similar_chunks, search_hybrid_chunks
from backend.embeddings import Embedder, GoogleEmbedder
from backend.parsers import parse_document
from backend.retrieval import Reranker


def compute_file_hash(path: Path) -> str:
  """Dosya içeriğinin SHA-256 özetini hesaplar."""
  
  hasher = hashlib.sha256()

  with path.open("rb") as f:
    for block in iter(lambda: f.read(65536), b""):
      hasher.update(block)
  
  return hasher.hexdigest()


class RAGService:
  """DOCX/PDF ingest ve pgvector retrieval akşını yöneten ana servis."""
  
  def __init__(self) -> None:
    use_google_emb = settings.embedding_provider.strip().lower() == "google"
    self.tokenizer = load_tokenizer(
        model_name=settings.embedding_model,
        local_files_only=settings.hf_local_files_only,
        use_simple=use_google_emb,
    )
    if use_google_emb:
      self.embedder = GoogleEmbedder(
          api_key=settings.gemini_api_key,
          model_name=settings.google_embedding_model,
          output_dim=settings.embedding_dim,
      )
    else:
      self.embedder = Embedder(
          model_name=settings.embedding_model,
          local_files_only=settings.hf_local_files_only,
          max_seq_length=settings.chunk_size,
          num_threads=settings.cpu_num_threads,
          truncate_dim=settings.embedding_dim if settings.embedding_dim < 768 else None,
      )
    self.reranker = (
        Reranker(
            model_name=settings.reranker_model,
            max_length=settings.reranker_max_length,
            num_threads=settings.cpu_num_threads,
            batch_size=settings.reranker_batch_size,
            local_files_only=settings.hf_local_files_only,
        )
        if settings.reranker_enabled
        else None
    )

  def ingest_document(self, user_id: UUID, file_path: str | Path, title: str | None = None) -> dict[str, Any]:
    """DOCX dosyasını ayrıştırır, parçalar, embed eder ve PostgreSQL'e kaydeder."""
    
    path = Path(file_path)
    if not path.exists():
      raise FileNotFoundError(f"Dosya bulunamadı: {path}")

    file_hash = compute_file_hash(path)
    existing = get_document_by_hash(user_id, file_hash)
    


    if existing is not None:
      return {
        "document_id": existing['id'],
        "filename": existing['filename'],
        "title": existing['title'],
        "chunk_count": existing['chunk_count'],
        "already_exists": True
      }

    doc_title = title.strip() if title else path.stem.replace("_", " ")
    blocks = parse_document(path)
    chunks = chunk_recursive(
      blocks,
      chunk_size=settings.chunk_size,
      overlap=settings.chunk_overlap,
      tokenizer=self.tokenizer
    )

    if not chunks:
      raise ValueError(f"Belgeden çıkarılabilir metin bulunamadı: {path.name}")

    # E5_doc stratejisi: embed metnine kısa belge etiketi ekle, orijinal text temiz kalsın
    embed_texts = [f"Belge: {doc_title}\n\n{c['text']}" for c in chunks]
    embeddings = self.embedder.embed_documents(embed_texts, batch_size=8)

    file_data = path.read_bytes()
    
    if path.suffix.lower() == ".pdf":
      mime_type = "application/pdf"
    elif path.suffix.lower() == ".docx":
      mime_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:
      mime_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"

    doc_id = insert_document_with_chunks(
      user_id=user_id,
      filename=path.name,
      title=doc_title,
      file_hash=file_hash,
      chunks=chunks,
      embeddings=embeddings,
      file_data=file_data,
      mime_type=mime_type
    )

    return {
      "document_id": doc_id,
      "filename": path.name,
      "title": doc_title,
      "chunk_count": len(chunks),
      "already_exists": False
    }

  def search(
      self, 
      user_id: UUID,
      query: str,
      top_k: int | None = None,
      document_id: UUID | None = None,
      document_ids: list[UUID] | None = None,
      mode: str = "hybrid",
      use_reranker: bool | None = None
    ) -> list[dict[str, Any]]:
    """Kullanıcı sorusunu hybrid (vektör + FTS + RRF) veya yalnızca vektör ile arar."""

    k = top_k if top_k is not None else settings.top_k
    should_rerank = (self.reranker is not None) if use_reranker is None else (use_reranker and self.reranker is not None)
    fetch_k = max(k, settings.reranker_candidate_k) if should_rerank else k

    query_emb = self.embedder.embed_queries([query])[0]

    if mode == "vector":

      hits = search_similar_chunks(
        user_id=user_id,
        query_embedding=query_emb,
        top_k=fetch_k,
        document_id=document_id,
        document_ids=document_ids
      )
    else:
      hits = search_hybrid_chunks(
        user_id=user_id,
        query_text=query,
        query_embedding=query_emb,
        top_k=fetch_k,
        document_id=document_id,
        document_ids=document_ids
      )

    if should_rerank and hits:
      return self.reranker.rerank(query=query, hits=hits, top_k=k)

    return hits[:k]