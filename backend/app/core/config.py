from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "AI Recruiter Platform"
    debug: bool = False

    database_url: str = "postgresql+asyncpg://recruiter:recruiter@localhost:5432/recruiter_db"
    redis_url: str = "redis://localhost:6379/0"

    # LLM provider: ollama (local OpenAI-compat), openai, mock
    llm_provider: str = "ollama"
    llm_base_url: str = "http://localhost:11434/v1"
    llm_api_key: str = "ollama"
    llm_temperature: float = 0.2
    llm_max_tokens: int = 2048

    # Legacy OpenAI (optional fallback)
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    # Per-family model IDs (Ollama tags — adjust to your local pulls)
    model_qwen2_5_7b: str = "qwen2.5:7b-instruct"
    model_mistral_7b: str = "mistral:7b-instruct-v0.3"
    model_llama3_8b: str = "llama3.1:8b-instruct"

    # Embeddings: local sentence-transformers (BGE / E5) or openai
    embedding_provider: str = "local"  # local | openai | mock
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_fallback_model: str = "intfloat/e5-small-v2"
    openai_embedding_model: str = "text-embedding-3-small"

    upload_dir: str = "./uploads"
    use_mock_llm: bool = False

    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    @property
    def effective_mock_llm(self) -> bool:
        if self.use_mock_llm or self.llm_provider == "mock":
            return True
        if self.llm_provider == "openai" and not self.openai_api_key.strip():
            return True
        return False

    @property
    def effective_mock_embeddings(self) -> bool:
        if self.use_mock_llm or self.embedding_provider == "mock":
            return True
        if self.embedding_provider == "openai" and not self.openai_api_key.strip():
            return True
        return False


@lru_cache
def get_settings() -> Settings:
    return Settings()
