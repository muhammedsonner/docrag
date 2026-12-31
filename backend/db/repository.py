"""documents ve chunks tabloları için CRUD ve pgvector benzerlik araması."""

from __future__ import annotations

from uuid import UUID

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


# --- Users CRUD ---

def create_user(email: str, full_name: str, password_hash: str) -> dict[str, Any]:
  """Yeni kullanıcı kaydı oluşturur ve parola hash'i hariç kaydı döndürür."""

  sql = """
    INSERT INTO users (email, full_name, password_hash)
    VALUES (%s, %s, %s)
    RETURNING id, email, full_name, created_at
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (email.strip().lower(), full_name.strip(), password_hash))
      return cur.fetchone()


def get_user_by_email(email: str) -> dict[str, Any] | None:
  """E-posta ile kullanıcıyı (login doğrulaması için password_hash dahil) getirir."""

  sql = """
    SELECT id, email, full_name, password_hash, created_at
    FROM users
    WHERE email = %s
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (email.strip().lower(),))
      return cur.fetchone()


def get_user_by_id(user_id: UUID) -> dict[str, Any] | None:
  """UUID ile kullanıcıyı (password_hash olmadan) getirir."""

  sql = """
    SELECT id, email, full_name, created_at
    FROM users
    WHERE id = %s
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (user_id,))
      return cur.fetchone()


# --- Document & Chunk CRUD ---

def get_document_by_hash(user_id: UUID, file_hash: str) -> dict[str, Any] | None:
  """Kullanıcıda aynı SHA-256 özetine sahip belge varsa kaydını döndürür."""
  
  sql = """
      SELECT id, filename, title, file_hash, chunk_count, created_at
      FROM documents
      WHERE user_id = %s AND file_hash = %s
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (user_id, file_hash))
      return cur.fetchone()


def insert_document_with_chunks(
      user_id: UUID,
      filename: str, 
      title: str, 
      file_hash: str, 
      chunks: list[dict[str, Any]], 
      embeddings: np.ndarray, 
      file_data: bytes | None = None, 
      mime_type: str | None = None
    ) -> UUID:
  """Belgeyi ve tüm chunk + embedding kayıtlarını tek transaction içinde ekler."""

  if len(chunks) != len(embeddings):
    raise ValueError(f"Chunk ({len(chunks)}) ve embedding({len(embeddings)}) sayıları eşleşmiyor.")

  doc_sql = """
      INSERT INTO documents (user_id, filename, title, file_hash, chunk_count, file_data, mime_type)
      VALUES (%s, %s, %s, %s, %s, %s, %s)
      RETURNING id
  """

  chunk_sql = """
      INSERT INTO chunks (document_id, chunk_index, section_path, text, token_count, embedding)
      VALUES (%s, %s, %s, %s, %s, %s)
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(doc_sql, (user_id, filename, title, file_hash, len(chunks), file_data, mime_type))
      doc_id: UUID = cur.fetchone()['id']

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


def list_documents(user_id: UUID) -> list[dict[str, Any]]:
  """Kullanıcıya ait tüm belgeleri yeniden eskiye doğru listeler."""
  
  sql = """
    SELECT id, filename, title, chunk_count, (file_data IS NOT NULL) AS has_file, created_at
    FROM documents
    WHERE user_id = %s
    ORDER BY created_at DESC, id ASC
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (user_id,))
      return cur.fetchall()


def delete_document(user_id: UUID, document_id: UUID) -> bool:
  """Kullanıcıya ait belgeyi (ve CASCADE ile tüm chunk'larını) siler."""
  
  sql = """
    DELETE FROM documents 
    WHERE user_id = %s AND id = %s
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (user_id, document_id))
      return cur.rowcount > 0


def update_document_title(user_id: UUID, document_id: UUID, title:str) -> dict[str, Any] | None:
  """Kullanıcıya ait belgenin başlığını günceller ve güncel kaydı döndürür."""

  sql = """
    UPDATE documents
    SET title = %s
    WHERE user_id = %s AND id = %s
    RETURNING id, filename, title, chunk_count, (file_data IS NOT NULL) AS has_file, created_at
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (title, user_id, document_id))
      return cur.fetchone()


def get_document_file(user_id: UUID, document_id: UUID) -> dict[str, Any] | None:
  """Kullanıcıya ait belgenin orijinal dosya baytlarını ve MIME türünü döndürür."""

  sql = """
    SELECT filename, mime_type, file_data
    FROM documents
    WHERE user_id = %s AND id = %s AND file_data IS NOT NULL
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (user_id, document_id,))
      return cur.fetchone()


def get_document_chunks(user_id: UUID, document_id: UUID) -> list[dict[str, Any]]:
  """Kullanıcıya ait belgenin tüm chunk'ları okuma sırasına göre döndürür."""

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
    WHERE d.user_id = %s AND c.document_id = %s
    ORDER BY c.chunk_index ASC  
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (user_id, document_id,))
      return cur.fetchall()


def _normalize_doc_ids(
    document_id: UUID | None = None,
    document_ids: list[UUID] | None = None,
  ) -> list[UUID] | None:
  """Tekli veya çoklu belge filtresini benzersiz UUID listesine normalize eder."""
  if document_ids:
    return list(dict.fromkeys(document_ids))
  if document_id is not None:
    return [document_id]
  return None


def search_similar_chunks(
    user_id: UUID,
    query_embedding: np.ndarray,
    top_k: int = 5,
    document_id: UUID | None = None,
    document_ids: list[UUID] | None = None,
  ) -> list[dict[str, Any]]:

  """Kullanıcının belgeleri içinde kosinüs benzerliğine göre en yakın top_k chunk'ı getirir."""
  
  q_vec = np.asarray(query_embedding, dtype = np.float32)
  filter_ids = _normalize_doc_ids(document_id=document_id, document_ids=document_ids)

  if filter_ids:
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
      WHERE d.user_id = %s AND c.document_id = ANY(%s)
      ORDER BY c.embedding <=> %s
      LIMIT %s
    """

    params: tuple[Any, ...] = (q_vec, user_id, filter_ids, q_vec, top_k)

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
      WHERE d.user_id = %s
      ORDER BY c.embedding <=> %s
      LIMIT %s
    """

    params = (q_vec, user_id, q_vec, top_k)

  
  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, params)
      return cur.fetchall()


def search_hybrid_chunks(
  user_id: UUID,
  query_text: str,
  query_embedding: np.ndarray,
  top_k: int = 5,
  document_id: UUID | None = None,
  document_ids: list[UUID] | None = None,
  candidate_k: int = 20,
  rrf_k: int = 20,
  vec_weight: float = 0.75,
  fts_weight: float = 0.25,
) -> list[dict[str, Any]]:
  """Kullanıcının belgeleri içinde pgvector + tsvector hibrit aramasını RRF ile birleştirir."""

  q_vec = np.asarray(query_embedding, dtype=np.float32)
  fts_query = _clean_fts_query(query_text)
  cand_k = max(candidate_k, top_k)
  missing_rank = cand_k + 1

  filter_ids = _normalize_doc_ids(document_id=document_id, document_ids=document_ids)
  doc_filter = "AND c.document_id = ANY(%(document_ids)s)" if filter_ids else ""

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
          JOIN documents d ON d.id = c.document_id
          WHERE d.user_id = %(user_id)s {doc_filter}
          ORDER BY c.embedding <=> %(q_vec)s, c.id ASC
          LIMIT %(candidate_k)s
      ),

      fts_matches AS (
          SELECT
              c.id,
              ts_rank_cd(c.search_tsv, ts_q.q) AS fts_score
          FROM chunks c
          JOIN documents d ON d.id = c.document_id, ts_q
          WHERE ts_q.q IS NOT NULL
            AND d.user_id = %(user_id)s
            AND c.search_tsv @@ ts_q.q {doc_filter}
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
    "user_id": user_id,
    "fts_query": fts_query,
    "q_vec": q_vec,
    "candidate_k": cand_k,
    "missing_rank": missing_rank,
    "rrf_k": rrf_k,
    "vec_weight": vec_weight,
    "fts_weight": fts_weight,
    "top_k": top_k,
  }

  if filter_ids:
    params["document_ids"] = filter_ids

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, params)
      return cur.fetchall()


# --- Conversations & Messages CRUD


def document_exists_for_user(user_id: UUID, document_id: UUID) -> bool:
  """Belgenin ilgili kullanıcıya ait olup olmadığını kontrol eder."""

  sql = "SELECT 1 FROM documents WHERE id = %s AND user_id = %s;"

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (document_id, user_id))
      return cur.fetchone() is not None


def documents_exist_for_user(user_id: UUID, document_ids: list[UUID]) -> bool:
  """Verilen tüm belgelerin ilgili kullanıcıya ait olduğunu doğrular."""
  unique_ids = list(dict.fromkeys(document_ids))
  if not unique_ids:
    return True

  sql = "SELECT COUNT(*) AS cnt FROM documents WHERE user_id = %s AND id = ANY(%s);"

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (user_id, unique_ids))
      row = cur.fetchone()
      return bool(row and row["cnt"] == len(unique_ids))


_CONV_SELECT_SQL = """
  SELECT
      c.id,
      c.user_id,
      c.document_id,
      COALESCE(
          (
              SELECT array_agg(cd.document_id ORDER BY cd.added_at ASC, cd.document_id ASC)
              FROM conversation_documents cd
              WHERE cd.conversation_id = c.id
          ),
          ARRAY[]::uuid[]
      ) AS document_ids,
      c.title,
      c.created_at,
      c.updated_at
  FROM conversations c
"""


def create_conversation(
    user_id: UUID,
    document_id: UUID | None = None,
    document_ids: list[UUID] | None = None,
    title: str = "Yeni sohbet",
  ) -> dict[str, Any]:
  """Yeni bir sohbet oturumu ve bağlı belgelerini oluşturur."""

  normalized_ids = _normalize_doc_ids(document_id=document_id, document_ids=document_ids) or []
  primary_doc_id = normalized_ids[0] if normalized_ids else None

  insert_sql = """
    INSERT INTO conversations (user_id, document_id, title)
    VALUES (%s, %s, %s)
    RETURNING id, user_id, document_id, title, created_at, updated_at;
  """

  link_sql = """
    INSERT INTO conversation_documents (conversation_id, document_id)
    VALUES (%s, %s)
    ON CONFLICT DO NOTHING;
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(insert_sql, (user_id, primary_doc_id, title.strip() or "Yeni sohbet"))
      conv = cur.fetchone()
      if normalized_ids:
        cur.executemany(link_sql, [(conv["id"], doc_id) for doc_id in normalized_ids])
      conv["document_ids"] = normalized_ids
      return conv


def list_conversations(user_id: UUID) -> list[dict[str, Any]]:
  """Kullanıcının sohbetlerini bağlı belgeleriyle birlikte en yeniden eskiye listeler."""

  sql = f"""
    {_CONV_SELECT_SQL}
    WHERE c.user_id = %s
    ORDER BY c.updated_at DESC, c.created_at DESC;
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (user_id,))
      return cur.fetchall()


def get_conversation(user_id: UUID, conversation_id: UUID) -> dict[str, Any] | None:
  """Kullanıcıya ait tek bir sohbeti bağlı belge listesiyle birlikte getirir."""

  sql = f"""
    {_CONV_SELECT_SQL}
    WHERE c.id = %s AND c.user_id = %s;
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (conversation_id, user_id))
      return cur.fetchone()


def add_documents_to_conversation(
    user_id: UUID,
    conversation_id: UUID,
    document_ids: list[UUID],
  ) -> dict[str, Any] | None:
  """Mevcut sohbete yeni belge(ler) ekler; mevcut belgeleri kaldırmadan karma kapsama geçirir."""

  unique_ids = list(dict.fromkeys(document_ids))

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(
        "SELECT id, document_id FROM conversations WHERE id = %s AND user_id = %s;",
        (conversation_id, user_id),
      )
      existing = cur.fetchone()
      if existing is None:
        return None

      if unique_ids:
        cur.executemany(
          """
          INSERT INTO conversation_documents (conversation_id, document_id)
          VALUES (%s, %s)
          ON CONFLICT DO NOTHING;
          """,
          [(conversation_id, doc_id) for doc_id in unique_ids],
        )
        if existing["document_id"] is None:
          cur.execute(
            "UPDATE conversations SET document_id = %s, updated_at = NOW() WHERE id = %s;",
            (unique_ids[0], conversation_id),
          )
        else:
          cur.execute(
            "UPDATE conversations SET updated_at = NOW() WHERE id = %s;",
            (conversation_id,),
          )

      cur.execute(f"{_CONV_SELECT_SQL} WHERE c.id = %s AND c.user_id = %s;", (conversation_id, user_id))
      return cur.fetchone()


def update_conversation(
    user_id: UUID,
    conversation_id: UUID,
    title: str | None = None,
    document_id: UUID | None = None,
    update_document_id: bool = False
  ) -> dict[str, Any] | None:
  """Sohbet başlığını (veya geriye dönük uyumluluk için ek belgeyi) günceller."""

  sets: list[str] = ["updated_at = NOW()"]
  params: list[Any] = []

  if title is not None:
    sets.append("title = %s")
    params.append(title.strip())

  if update_document_id and document_id is not None:
    sets.append("document_id = COALESCE(document_id, %s)")
    params.append(document_id)

  params.extend([conversation_id, user_id])
  sql = f"""
    UPDATE conversations
    SET {', '.join(sets)}
    WHERE id = %s AND user_id = %s
    RETURNING id;
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, tuple(params))
      if cur.fetchone() is None:
        return None
      if update_document_id and document_id is not None:
        cur.execute(
          """
          INSERT INTO conversation_documents (conversation_id, document_id)
          VALUES (%s, %s)
          ON CONFLICT DO NOTHING;
          """,
          (conversation_id, document_id),
        )
      cur.execute(f"{_CONV_SELECT_SQL} WHERE c.id = %s AND c.user_id = %s;", (conversation_id, user_id))
      return cur.fetchone()


def delete_conversation(user_id: UUID, conversation_id: UUID) -> bool:
  """Kullanıcıya ait sohbeti (ve CASCADE ile mesajlarını) siler."""
  sql = "DELETE FROM conversations WHERE id = %s AND user_id = %s;"
  
  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (conversation_id, user_id))
      return cur.rowcount > 0

    
def list_messages(user_id: UUID, conversation_id: UUID) -> list[dict[str, Any]]:
  """Kullanıcıya ait sohbetin mesajlarını kronolojik sırada getirir."""

  sql = """
    SELECT
        m.id,
        m.conversation_id,
        m.role,
        m.content,
        m.provider,
        m.model,
        m.search_mode,
        m.sources,
        m.created_at
    FROM messages m
    JOIN conversations c ON c.id = m.conversation_id
    WHERE m.conversation_id = %s AND c.user_id = %s
    ORDER BY m.created_at ASC, m.id ASC;
  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(sql, (conversation_id, user_id))
      return cur.fetchall()


def add_message(
    conversation_id: UUID,
    role: str,
    content: str,
    provider: str | None = None,
    model: str | None = None,
    search_mode: str | None = None,
    sources: list[dict[str, Any]] | None = None
  ) -> dict[str, Any]:
  """Sohbete yeni mesaj ekler ve sohbetin updated_at zamanını günceller."""

  insert_sql = """
    INSERT INTO messages (conversation_id, role, content, provider, model, search_mode, sources)
    VALUES (%s, %s, %s, %s, %s, %s, %s)
    RETURNING id, conversation_id, role, content, provider, model, search_mode, sources, created_at;
  """

  touch_sql = "UPDATE conversations SET updated_at = NOW() WHERE id = %s"

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(insert_sql, (conversation_id, role, content, provider, model, search_mode, Jsonb(sources or [])),)

      msg = cur.fetchone()
      
      cur.execute(touch_sql, (conversation_id,))
      return msg

