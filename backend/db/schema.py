"""docrag veritabanı tablolarını ve pgvector indekslerini oluşturur."""

from backend.config import settings
from backend.db.connection import get_connection


def init_db() -> None:
  """vector eklentisini, documents/chunks tablolarını ve indekslerini oluşturur."""

  dim = settings.embedding_dim

  ddl = f"""
  
  CREATE EXTENSION IF NOT EXISTS vector;

  CREATE TABLE IF NOT EXISTS documents (
    id SERIAL PRIMARY KEY,
    filename TEXT NOT NULL,
    title TEXT NOT NULL,
    file_hash TEXT NOT NULL UNIQUE,
    chunk_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
  );

  CREATE TABLE IF NOT EXISTS chunks (
    id SERIAL PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    section_path JSONB NOT NULL DEFAULT '[]'::jsonb,
    text TEXT NOT NULL,
    token_count INTEGER NOT NULL,
    embedding vector({dim}) NOT NULL
  );


  CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks (document_id);


  CREATE INDEX IF NOT EXISTS idx_chunks_embedding_hnsw ON chunks USING hnsw (embedding vector_cosine_ops);


  ALTER TABLE chunks
      ADD COLUMN IF NOT EXISTS search_tsv tsvector
      GENERATED ALWAYS AS (to_tsvector('turkish', coalesce(text, ''))) STORED;


  CREATE INDEX IF NOT EXISTS idx_chunks_search_tsv
      ON chunks USING gin (search_tsv);


  ALTER TABLE documents
  ADD COLUMN IF NOT EXISTS file_data BYTEA;

  
  ALTER TABLE documents
  ADD COLUMN IF NOT EXISTS mime_type TEXT;

  """

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(ddl)


if __name__ == '__main__':
  init_db()
  print("Veritabanı şeması başarıyla oluşturuldu / doğrulandı.")