"""FastAPI istek ve yanıt şemaları (Pydantic v2)"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class HealthResponse(BaseModel):
  status: str
  embedding_model: str
  embedding_dim: int
  max_upload_mb: float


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
  rerank_score: float | None = None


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
  document_ids: list[UUID] | None = Field(default=None, description="Sohbete bağlanacak belge ID listesi (boş/None = tüm belgeler)")
  title: str | None = Field(default=None, max_length=200)


class ConversationAddDocumentsRequest(BaseModel):
  document_ids: list[UUID] = Field(..., min_length=1, description="Mevcut sohbete eklenecek yeni belge ID'leri")


class ConversationUpdateRequest(BaseModel):
  title: str | None = Field(default=None, min_length=1, max_length=200)
  document_id: UUID | None = Field(default=None, examples=[None])


class ConversationOut(BaseModel):
  id: UUID
  user_id: UUID
  document_id: UUID | None = None
  document_ids: list[UUID] = Field(default_factory=list)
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
  target_document_ids: list[UUID] | None = Field(default=None, description="@ ile bu soruyu belirli belge(ler)e yönlendir")
  provider: str | None = Field(default=None, examples=[None])
  model: str | None = Field(default=None, examples=[None])
  search_mode: Literal["hybrid", "vector"] = Field(default="hybrid")


class ConversationAskResponse(BaseModel):
  conversation: ConversationOut
  user_message: MessageOut
  assistant_message: MessageOut


class TranscribeStatusResponse(BaseModel):
  enabled: bool
  ready: bool
  model: str
  model_dir: str


class TranscribeResponse(BaseModel):
  text: str
  model: str
  duration_ms: int