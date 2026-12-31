"""docrag veritabanı tablolarını ve pgvector indekslerini oluşturur."""

import sys

from backend.config import settings
from backend.db.connection import get_connection


def reset_db() -> None:
  """Mevcut tüm docrag tablolarını siler (yalnızca şema sıfırlama için)."""

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(
        """
          DROP TABLE IF EXISTS messages, conversation_documents, conversations, chunks, documents, users CASCADE;
        """
        )


def init_db() -> None:
  """vector eklentisini, tüm tabloları (UUID) ve indekslerini oluşturur."""

  dim = settings.embedding_dim

  ddl = f"""
  
  CREATE EXTENSION IF NOT EXISTS vector;

  
  CREATE TABLE IF NOT EXISTS users(
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
  );


  CREATE TABLE IF NOT EXISTS documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    title TEXT NOT NULL,
    file_hash TEXT NOT NULL,
    chunk_count INTEGER NOT NULL DEFAULT 0,
    file_data BYTEA,
    mime_type TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, file_hash)
  );


  CREATE INDEX IF NOT EXISTS idx_documents_user_id ON documents (user_id);


  CREATE TABLE IF NOT EXISTS chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    section_path JSONB NOT NULL DEFAULT '[]'::jsonb,
    text TEXT NOT NULL,
    token_count INTEGER NOT NULL,
    embedding vector({dim}) NOT NULL,
    search_tsv tsvector GENERATED ALWAYS AS (to_tsvector('turkish', coalesce(text, ''))) STORED
  );


  CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks (document_id);
  
  
  CREATE INDEX IF NOT EXISTS idx_chunks_embedding_hnsw ON chunks USING hnsw (embedding vector_cosine_ops);


  CREATE INDEX IF NOT EXISTS idx_chunks_search_tsv ON chunks USING gin (search_tsv);


  CREATE TABLE IF NOT EXISTS conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    document_id UUID REFERENCES documents(id) ON DELETE SET NULL,
    title TEXT NOT NULL DEFAULT 'Yeni sohbet',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
  );


  CREATE INDEX IF NOT EXISTS idx_conversations_user_updated ON conversations (user_id, updated_at DESC);


  CREATE TABLE IF NOT EXISTS conversation_documents (
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    added_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (conversation_id, document_id)
  );


  CREATE INDEX IF NOT EXISTS idx_conversation_documents_doc_id ON conversation_documents (document_id);


  INSERT INTO conversation_documents (conversation_id, document_id)
  SELECT id, document_id
  FROM conversations
  WHERE document_id IS NOT NULL
  ON CONFLICT DO NOTHING;


  CREATE TABLE IF NOT EXISTS messages(
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    provider TEXT,
    model TEXT,
    search_mode TEXT,
    sources JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
  );


  CREATE INDEX IF NOT EXISTS idx_messages_conversation_id ON messages (conversation_id, created_at ASC, id ASC);
"""

  with get_connection() as conn:
    with conn.cursor() as cur:
      cur.execute(ddl)


if __name__ == '__main__':
  
  if "--reset" in sys.argv:
    reset_db()
    print("Eski tablolar temizlendi.")

  init_db()
  print("Veritabanı şeması başarıyla oluşturuldu / doğrulandı.")