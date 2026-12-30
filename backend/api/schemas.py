"""FastAPI istek ve yanıt şemaları (Pydantic v2)"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class HealthResponse(BaseModel):
  status: str
  embedding_model: str
  embedding_dim: int


# --- Auth ---

class RegisterRequest(BaseModel):
  email: EmailStr
  full_name: str = Field(..., min_length=2, max_length=120)
  password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
  email: EmailStr
  password: str = Field(..., min_length=1, max_length=128)


class UserOut(BaseModel):
  id: UUID
  email: EmailStr
  full_name: str
  created_at: datetime


class DocumentOut(BaseModel):
  id: UUID
  filename: str
  title: str
  chunk_count: int
  has_file: bool = False
  created_at: datetime


class DocumentUpdateRequest(BaseModel):
  title: str = Field(..., min_length=1, max_length=200, description="Yeni belge başlığı")


class ChunkOut(BaseModel):
  id: UUID
  document_id: UUID
  filename: str
  document_title: str
  chunk_index: int
  section_path: list[str]
  text: str
  token_count: int


class IngestResponse(BaseModel):
  document_id: UUID
  filename: str
  title: str
  chunk_count: int
  already_exists: bool


class SearchRequest(BaseModel):
  query: str = Field(..., min_length=1, description="Kullanıcı sorusu")
  top_k: int | None = Field(default=None, ge=1, le=20, examples=[5], description="Dönecek chunk sayısı")
  document_id: UUID | None = Field(default=None, examples=[None], description="Belirli bir belgeye filtrele")
  search_mode: Literal["hybrid", "vector"] = Field(default="hybrid", description="Arama modu: hybrid veya vector")


class SearchHit(BaseModel):
  id: UUID
  document_id: UUID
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
  document_id: UUID | None = Field(default=None, examples=[None])
  provider: str | None = Field(default=None, examples=[None], description="Sağlayıcı seçimi: gemini, groq, openrouter, ollama")
  model: str | None = Field(default=None, examples=[None], description="Varsayılan LLM modelini istek bazında geçersiz kıl")
  search_mode: Literal["hybrid", "vector"] = Field(default="hybrid", description="Arama modu: hybrid veya vector")


class AskResponse(BaseModel):
  query: str
  answer: str
  provider: str
  model: str
  sources: list[SearchHit]


  # --- Conversation & Messages ---

class ConversationCreateRequest(BaseModel):
  document_id: UUID | None = Field(default=None, examples=[None])
  title: str | None = Field(default=None, max_length=200)


class ConversationUpdateRequest(BaseModel):
  title: str | None = Field(default=None, min_length=1, max_length=200)
  document_id: UUID | None = Field(default=None, examples=[None])


class ConversationOut(BaseModel):
  id: UUID
  user_id: UUID
  document_id: UUID | None = None
  title: str
  created_at: datetime
  updated_at: datetime


class MessageOut(BaseModel):
  id: UUID
  conversation_id: UUID
  role: Literal["user", "assistant"]
  content: str
  provider: str | None = None
  model: str | None = None
  search_mode: str | None = None
  sources: list[SearchHit] = Field(default_factory=list)
  created_at: datetime


class ConversationAskRequest(BaseModel):
  query: str = Field(..., min_length=1, description="Kullanıcı sorusu")
  top_k: int | None = Field(default=None, ge=1, le=25, examples=[5])
  document_id: UUID | None = Field(default=None, examples=[None])
  provider: str | None = Field(default=None, examples=[None])
  model: str | None = Field(default=None, examples=[None])
  search_mode: Literal["hybrid", "vector"] = Field(default="hybrid")


class ConversationAskResponse(BaseModel):
  conversation: ConversationOut
  user_message: MessageOut
  assistant_message: MessageOut