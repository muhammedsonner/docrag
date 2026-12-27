"""Uygulama genelindeki yapılandırma ayarları (.env üzerinden okunur)."""

from urllib.parse import quote_plus
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
  model_config = SettingsConfigDict(
    env_file=".env",
    env_file_encoding="utf-8",
    extra="ignore"
  )

  # PostgreSQL bağlantısı
  database_host: str
  database_port: int
  database_username: str
  database_password: str
  database_name: str

  # RAG varsayılanları
  embedding_model: str = "google/embeddinggemma-2"
  embedding_dim: int = 768
  chunk_size: int = 512
  top_k: int = 5

  # LLM ayarları (OpenAI-uyumlu: Gemini API, Ollama, LM Studio, OpenAI vb.)
  llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
  llm_api_key: str = ""
  llm_model: str = "gemma-4-31b-it"
  llm_temperature: float = 0.2

  @property
  def database_url(self) -> str:
    """psycopg için güvenli bağlantı adresi üretir"""
    user = quote_plus(self.database_username)
    password = quote_plus(self.database_password)

    return (f"postgresql://{user}:{password}@{self.database_host}:{self.database_port}/{self.database_name}")


settings = Settings()