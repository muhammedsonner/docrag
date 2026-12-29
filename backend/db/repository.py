"""documents ve chunks tabloları için CRUD ve pgvector benzerlik araması."""

from __future__ import annotations

import re
from typing import Any

import numpy as np
from psycopg.types.json import Jsonb

from backend.db.connection import get_connection


_TR_QUERY_STOPWORDS = {
  "kim", "kimler", "kime", "kimi", "kimin", "kimde", "kimden", "kimdir", "kimlere",
  "hangi", "hangisi", "hangileri",
  "ne", "nedir", "neler", "nelerdir", "neyi", "neye", "nerede", "nereden", "nereye",
  "nasıl", "neden", "niçin", "niye", "kaç", "kaçıncı", "kadar",
  "mi", "mı", "mu", "mü", "midir", "mıdır", "mudur", "müdür",
  "bu", "şu", "o", "bir", "ve", "ile", "için", "de", "da", "ki", "ya", "veya",
  "var", "vardır", "yok", "olan", "olarak", "göre", "dair", "ilgili", "hakkında",
  "düşüyor", "düşen", "yer", "alan", "alıyor",
}


def _clean_fts_query(query_text: str) -> str:
  """FTS sorgusundan gürültü yaratan Türkçe soru zamirlerini ve dolgu kelimeleri çıkarır."""
  tokens = re.findall(r"\w+", query_text.lower())
  kept = [t for t in tokens if len(t) >= 2 and t not in _TR_QUERY_STOPWORDS]
  return " ".join(kept)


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


def insert_document_with_chunks(
      filename: str, 
      title: str, 
      file_hash: str, 
      chunks: list[dict[str, Any]], 
      embeddings: np.ndarray, 
      file_data: bytes | None = None, 
      mime_type: str | None = None
    ) -> int:
  """Belgeyi ve tüm chunk + embedding kayıtlarını tek transaction içinde ekler."""

  if len(chunks) != len(embeddings):
    raise ValueError(f"Chunk ({len(chunks)}) ve embedding({len(embeddings)}) sayıları eşleşmiyor.")

  doc_sql = """
      INSERT INTO documents (filename, title, file_hash, chunk_count, file_data, mime_type)
      VALUES (%s, %s, %s, %s, %s, %s)
      RETURNING id
  """

  chunk_sql = """
      INSERT INTO chunks (document_id, chunk_index, section_path, text, token_count, embedding)
      VALUES (%s, %s, %s, %s, %s, %s)
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(doc_sql, (filename, title, file_hash, len(chunks), file_data, mime_type))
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
    SELECT id, filename, title, chunk_count, (file_data IS NOT NULL) AS has_file, created_at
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


def update_document_title(document_id: int, title:str) -> dict[str, Any] | None:
  """Belgenin başlığını günceller ve güncel kaydı döndürür."""

  sql = """
    UPDATE documents
    SET title = %s
    WHERE id = %s
    RETURNING id, filename, title, chunk_count, (file_data IS NOT NULL) AS has_file, created_at
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (title, document_id))
      return cur.fetchone()


def get_document_file(document_id: int) -> dict[str, Any] | None:
  """Belgenin orijinal dosya baytlarını ve MIME türünü döndürür."""

  sql = """
    SELECT filename, mime_type, file_data
    FROM documents
    WHERE id = %s AND file_data IS NOT NULL
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (document_id,))
      return cur.fetchone()


def get_document_chunks(document_id: int) -> list[dict[str, Any]]:
  """Belgeye ait tüm chunk'ları okuma sırasına göre döndürür."""

  sql = """
    SELECT 
        c.id, 
        c.document_id, 
        d.filename, 
        d.title AS document_title, 
        c.chunk_index, 
        c.section_path, 
        c.text, 
        c.token_count
    FROM chunks c
    JOIN documents d ON d.id = c.document_id
    WHERE c.document_id = %s
    ORDER BY c.chunk_index ASC  
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (document_id,))
      return cur.fetchall()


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


def search_hybrid_chunks(
  query_text: str,
  query_embedding: np.ndarray,
  top_k: int = 5,
  document_id: int | None = None,
  candidate_k: int = 20,
  rrf_k: int = 20,
  vec_weight: float = 0.75,
  fts_weight: float = 0.25,
) -> list[dict[str, Any]]:
  """pgvector (anlamsal) + PostgreSQL tsvector (kelime) sonuçlarını taban cezalı ağırlıklı RRF ile birleştirir."""

  q_vec = np.asarray(query_embedding, dtype=np.float32)
  fts_query = _clean_fts_query(query_text)
  cand_k = max(candidate_k, top_k)
  missing_rank = cand_k + 1

  doc_filter = "AND c.document_id = %(document_id)s" if document_id is not None else ""

  sql = f"""
      WITH ts_q AS (
          SELECT CASE
              WHEN %(fts_query)s = '' THEN NULL::tsquery
              ELSE NULLIF(
                  replace(plainto_tsquery('turkish', %(fts_query)s)::text, ' & ', ' | '),
                  ''
              )::tsquery
          END AS q
      ),

      vec_ranked AS (
        SELECT
            c.id,
            1 - (c.embedding <=> %(q_vec)s) AS similarity,
            ROW_NUMBER() OVER(ORDER BY c.embedding <=> %(q_vec)s, c.id ASC) AS vec_rank
        FROM chunks c
        WHERE TRUE {doc_filter}
        ORDER BY c.embedding <=> %(q_vec)s, c.id ASC
        LIMIT %(candidate_k)s
      ),

      fts_matches AS (
        SELECT
            c.id,
            ts_rank_cd(c.search_tsv, ts_q.q) AS fts_score
        FROM chunks c, ts_q
        WHERE ts_q.q IS NOT NULL AND c.search_tsv @@ ts_q.q {doc_filter}
      ),

      fts_ranked AS (
        SELECT
            id,
            fts_score,
            ROW_NUMBER() OVER(ORDER BY fts_score DESC, id ASC) AS fts_rank
        FROM fts_matches
        ORDER BY fts_score DESC, id ASC
        LIMIT %(candidate_k)s
      ),

      combined AS (
          SELECT
              COALESCE(v.id, f.id) AS id,
              COALESCE(v.similarity, 1 - (c.embedding <=> %(q_vec)s)) AS similarity,
              (%(vec_weight)s / (%(rrf_k)s + COALESCE(v.vec_rank, %(missing_rank)s)))
              + CASE
                  WHEN (SELECT q FROM ts_q) IS NULL THEN 0.0
                  ELSE (%(fts_weight)s / (%(rrf_k)s + COALESCE(f.fts_rank, %(missing_rank)s)))
                END AS rrf_score
          FROM vec_ranked v
          FULL OUTER JOIN fts_ranked f ON v.id = f.id
          JOIN chunks c ON c.id = COALESCE(v.id, f.id)
      )

      SELECT 
          c.id,
          c.document_id,
          d.filename,
          d.title AS document_title,
          c.chunk_index,
          c.section_path,
          c.text,
          c.token_count,
          combined.similarity,
          combined.rrf_score
      FROM combined
      JOIN chunks c ON c.id = combined.id
      JOIN documents d ON d.id = c.document_id
      ORDER BY combined.rrf_score DESC, combined.similarity DESC
      LIMIT %(top_k)s
  """

  params: dict[str, Any] = {
    "fts_query": fts_query,
    "q_vec": q_vec,
    "candidate_k": cand_k,
    "missing_rank": missing_rank,
    "rrf_k": rrf_k,
    "vec_weight": vec_weight,
    "fts_weight": fts_weight,
    "top_k": top_k,
  }

  if document_id is not None:
    params["document_id"] = document_id

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, params)
      return cur.fetchall()