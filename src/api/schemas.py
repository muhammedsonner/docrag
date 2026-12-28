"""FastAPI istek ve yanıt şemaları (Pydantic v2)"""

from datetime import datetime
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
  status: str
  embedding_model: str
  embedding_dim: int


class DocumentOut(BaseModel):
  id: int
  filename: str
  title: str
  chunk_count: int
  created_at: datetime


class IngestResponse(BaseModel):
  document_id: int
  filename: str
  title: str
  chunk_count: int
  already_exists: bool


class SearchRequest(BaseModel):
  query: str = Field(..., min_length=1, description="Kullanıcı sorusu")
  top_k: int | None = Field(default=None, ge=1, le=20, description="Dönecek chunk sayısı")
  document_id: int | None = Field(default=None, ge=1, description="Belirli bir belgeye filtrele")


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


class SearchResponse(BaseModel):
  query: str
  count: int
  results: list[SearchHit]


class AskRequest(BaseModel):
  query: str = Field(..., min_length=1, description="Kullanıcı sorusu")
  top_k: int | None = Field(default=None, ge=1, le=20)
  document_id: int | None = Field(default=None, ge=1)
  provider: str | None = Field(default=None, description="Sağlayıcı seçimi: gemini, groq, openrouter, ollama")
  model: str | None = Field(default=None, description="Varsayılan LLM modelini istek bazında geçersiz kıl")


class AskResponse(BaseModel):
  query: str
  answer: str
  provider: str
  model: str
  sources: list[SearchHit]