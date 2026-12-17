"""Runtime settings loaded from the environment."""

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_WEAK_SECRETS = {"dev-only-change-me", "change-me", ""}
_WEAK_ADMIN_PASSWORDS = {"", "password123", "KnowflowAdmin1", "change-me"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "KnowFlow AI"
    app_version: str = "0.1.0"
    environment: str = "development"
    log_level: str = "INFO"
    database_url: str = "sqlite:///./data/knowflow.db"
    data_dir: str = "./data"
    jwt_secret: str = "dev-only-change-me"
    jwt_expire_minutes: int = 720
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"
    rate_limit_per_minute: int = 60
    max_upload_bytes: int = 20 * 1024 * 1024
    chunk_size: int = 800
    chunk_overlap: int = 120
    embedding_backend: str = "sentence_transformers"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    rerank_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    rerank_enabled: bool = True
    qdrant_mode: str = "local"
    qdrant_path: str = "./data/qdrant"
    qdrant_url: str | None = None
    qdrant_collection: str = "knowflow_chunks"
    redis_url: str | None = None
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None
    langsmith_api_key: str | None = None
    langsmith_project: str = "knowflow"
    admin_email: str = "admin@knowflow.local"
    admin_password: str = "KnowflowAdmin1"
    admin_name: str = "KnowFlow Admin"
    admin_department: str = "General"
    retrieval_candidates: int = 20
    retrieval_limit: int = 4
    rrf_k: int = 60
    min_dense_score: float = 0.35
    strong_dense_score: float = 0.55

    @field_validator(
        "llm_base_url",
        "llm_api_key",
        "llm_model",
        "redis_url",
        "qdrant_url",
        "langsmith_api_key",
        mode="before",
    )
    @classmethod
    def blank_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    def require_production_secret(self) -> None:
        if self.environment != "production":
            return
        if self.jwt_secret in _WEAK_SECRETS:
            raise RuntimeError("Set JWT_SECRET before running in production.")
        if self.admin_password.strip() in _WEAK_ADMIN_PASSWORDS:
            raise RuntimeError("Set ADMIN_PASSWORD before running in production.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
