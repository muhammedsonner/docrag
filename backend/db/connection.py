"""PostgreSQL + pgvector bağlantı yönetimi."""

from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

from backend.config import settings


@contextmanager
def get_connection() -> Iterator[psycopg.Connection]:
  """pgvector kayıtlı ve dict_row destekli PostgreSQL bağlantısı açar"""
  
  conn = psycopg.connect(
    settings.database_url,
    row_factory=dict_row,
    prepare_threshold=None,
  )
  
  try:
    register_vector(conn)
    yield conn
    conn.commit()
  except Exception:
    conn.rollback()
    raise
  finally:
    conn.close()