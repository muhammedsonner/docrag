"""FastAPI istek ve yanıt şemaları (Pydantic v2)"""

from datetime import datetime
from pydantic import BaseModel, Field
from typing import Literal


class HealthResponse(BaseModel):
  status: str
  embedding_model: str
  embedding_dim: int


class DocumentOut(BaseModel):
  id: int
  filename: str
  title: str
  chunk_count: int
  has_file: bool = False
  created_at: datetime


class DocumentUpdateRequest(BaseModel):
  title: str = Field(..., min_length=1, max_length=200, description="Yeni belge başlığı")


class ChunkOut(BaseModel):
  id: int
  document_id: int
  filename: str
  document_title: str
  chunk_index: int
  section_path: list[str]
  text: str
  token_count: int


class IngestResponse(BaseModel):
  document_id: int
  filename: str
  title: str
  chunk_count: int
  already_exists: bool


class SearchRequest(BaseModel):
  query: str = Field(..., min_length=1, description="Kullanıcı sorusu")
  top_k: int | None = Field(default=None, ge=1, le=20, examples=[5], description="Dönecek chunk sayısı")
  document_id: int | None = Field(default=None, ge=1, examples=[None], description="Belirli bir belgeye filtrele")
  search_mode: Literal["hybrid", "vector"] = Field(default="hybrid", description="Arama modu: hybrid veya vector")


class SearchHit(BaseModel):
  id: int
  document_id: int
  filename: str
  document_title: str
  chunk_index: int
  section_path: list[str]
  text: str
  token_count: int
  similarity: float
  rrf_score: float | None = None


class SearchResponse(BaseModel):
  query: str
  count: int
  results: list[SearchHit]


class AskRequest(BaseModel):
  query: str = Field(..., min_length=1, description="Kullanıcı sorusu")
  top_k: int | None = Field(default=None, ge=1, le=20, examples=[5])
  document_id: int | None = Field(default=None, ge=1, examples=[None])
  provider: str | None = Field(default=None, examples=[None], description="Sağlayıcı seçimi: gemini, groq, openrouter, ollama")
  model: str | None = Field(default=None, examples=[None], description="Varsayılan LLM modelini istek bazında geçersiz kıl")
  search_mode: Literal["hybrid", "vector"] = Field(default="hybrid", description="Arama modu: hybrid veya vector")


class AskResponse(BaseModel):
  query: str
  answer: str
  provider: str
  model: str
  sources: list[SearchHit]