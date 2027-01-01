"""Uygulama genelindeki yapılandırma ayarları (.env üzerinden okunur)."""

from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # PostgreSQL bağlantısı
    database_host: str = "localhost"
    database_port: int = 5432
    database_username: str = "postgres"
    database_password: str = ""
    database_name: str = "docrag"

    # RAG varsayılanları
    embedding_model: str = "google/embeddinggemma-2"
    embedding_dim: int = 768
    chunk_size: int = 512
    chunk_overlap: int = 128
    top_k: int = 5
    cpu_num_threads: int = 8
    hf_local_files_only: bool = True

    # Cross-Encoder Reranker ayarları
    reranker_enabled: bool = True
    reranker_model: str = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
    reranker_candidate_k: int = 25
    reranker_max_length: int = 512
    reranker_batch_size: int = 8

    # Yerel dikte (Telegram TinyASR ONNX) ayarları
    asr_enabled: bool = True
    asr_repo_dir: str = ".hf_cache/tinyasr-onnx"
    asr_model_subdir: str = "onnx/tr-az/tr"
    asr_max_audio_mb: int = 15

    # Çok sağlayıcılı LLM ayarları (gemini, groq, openrouter, ollama)
    llm_provider: str = "gemini"
    llm_model: str = "gemini-3.5-flash-lite"
    llm_temperature: float = 0.3
    llm_fallback_chain: str = (
        "gemini:gemini-3.5-flash-lite,"
        "gemini:gemini-3.1-flash-lite,"
        "groq:openai/gpt-oss-120b,"
        "openrouter:openrouter/free,"
        "gemini:gemma-4-26b-a4b-it"
    )

    # Sağlayıcı anahtarları ve özel URL'ler
    gemini_api_key: str = ""
    groq_api_key: str = ""
    openrouter_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434/v1"

    # Auth / JWT ayarları
    jwt_secret_key: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 30 # 30 gün
    auth_cookie_name: str = "docrag_session"

    @property
    def database_url(self) -> str:
        """psycopg için güvenli bağlantı adresi üretir."""
        user = quote_plus(self.database_username)
        password = quote_plus(self.database_password)
        return (
            f"postgresql://{user}:{password}"
            f"@{self.database_host}:{self.database_port}/{self.database_name}"
        )

    @property
    def parsed_fallback_chain(self) -> list[tuple[str, str]]:
        """'provider:model' biçimindeki fallback zincirini (provider, model) listesine çevirir."""
        pairs: list[tuple[str, str]] = []
        for item in self.llm_fallback_chain.split(","):
            item = item.strip()
            if not item or ":" not in item:
                continue
            provider, model = item.split(":", 1)
            provider, model = provider.strip().lower(), model.strip()
            if provider and model and (provider, model) not in pairs:
                pairs.append((provider, model))
        return pairs


settings = Settings()
