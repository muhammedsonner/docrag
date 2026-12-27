"""documents ve chunks tabloları için CRUD ve pgvector benzerlik araması."""

from __future__ import annotations

from typing import Any

import numpy as np
from psycopg.types.json import Jsonb

from src.db.connection import get_connection


def get_document_by_hash(file_hash: str) -> dict[str, Any] | None:
  """Aynı SHA-256 özetine sahip belge varsa kaydını döndürür"""
  
  sql = """
      SELECT id, filename, title, file_hash, chunk_count, created_at
      FROM documents
      WHERE file_hash = %s
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (file_hash,))
      return cur.fetchone()


def insert_document_with_chunks(filename: str, title: str, file_hash: str, chunks: list[dict[str, Any]],embeddings: np.ndarray) -> int:
  """Belgeyi ve tüm chunk + embedding kayıtlarını tek transaction içinde ekler."""

  if len(chunks) != len(embeddings):
    raise ValueError(f"Chunk ({len(chunks)}) ve embedding({len(embeddings)}) sayıları eşleşmiyor.")

  doc_sql = """
      INSERT INTO documents (filename, title, file_hash, chunk_count)
      VALUES (%s, %s, %s, %s)
      RETURNING id
  """

  chunk_sql = """
      INSERT INTO chunks (document_id, chunk_index, section_path, text, token_count, embedding)
      VALUES (%s, %s, %s, %s, %s, %s)
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(doc_sql, (filename, title, file_hash, len(chunks)))
      doc_id: int = cur.fetchone()['id']

      rows = [
        (
          doc_id,
          chunk['chunk_id'],
          Jsonb(chunk.get('section_path', [])),
          chunk['text'],
          chunk['token_count'],
          np.asarray(emb, dtype=np.float32)
        )
        for chunk, emb in zip(chunks, embeddings)
      ]
      cur.executemany(chunk_sql, rows)

  return doc_id


def list_documents() -> list[dict[str, Any]]:
  """Veritabanındaki tüm belgeleri yeniden eskiye doğru listeler."""
  
  sql = """
    SELECT id, filename, title, chunk_count, created_at
    FROM documents
    ORDER BY created_at DESC, id ASC
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql)
      return cur.fetchall()


def delete_document(document_id: int) -> bool:
  """Belgeyi (ve CASCADE ile tüm chunk'larını) siler."""
  
  sql = """
    DELETE FROM documents 
    WHERE id = %s
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (document_id,))
      return cur.rowcount > 0


def search_similar_chunks(query_embedding: np.ndarray, top_k: int = 5, document_id: int | None = None,) -> list[dict[str, Any]]:

  """Sorgu vektörüne kosinüs benzerliğine göre en yakın top_k chunk'ı getirir."""
  
  q_vec = np.asarray(query_embedding, dtype = np.float32)

  if document_id is not None:
    sql = """
      SELECT
          c.id,
          c.document_id,
          d.filename,
          d.title AS document_title,
          c.chunk_index,
          c.section_path,
          c.text,
          c.token_count,
          1 - (c.embedding <=> %s) AS similarity
      FROM chunks c
      JOIN documents d ON d.id = c.document_id
      WHERE c.document_id = %s
      ORDER BY c.embedding <=> %s
      LIMIT %s
    """

    params: tuple[Any, ...] = (q_vec, document_id, q_vec, top_k)

  else:
    sql = """
      SELECT
          c.id,
          c.document_id,
          d.filename,
          d.title AS document_title,
          c.chunk_index,
          c.section_path,
          c.text,
          c.token_count,
          1 - (c.embedding <=> %s) AS similarity
      FROM chunks c
      JOIN documents d ON d.id = c.document_id
      ORDER BY c.embedding <=> %s
      LIMIT %s
    """

    params = (q_vec, q_vec, top_k)

  
  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, params)
      return cur.fetchall()