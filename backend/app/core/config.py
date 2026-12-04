"""Application configuration, loaded from environment variables / backend/.env.

No secrets are hard-coded here. See backend/.env.example for every option.
"""
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    app_name: str = "West Bengal Citizen Assistant"
    environment: str = "development"

    # ---- Department APIs (from West_Bengal_Citizen_API_Integration_Documentation.docx) ----
    # mock -> in-process mock (backend/mock_department) serving the documented endpoints and sample responses
    # live -> the real department servers below
    department_api_mode: str = "mock"
    reward_api_base_url: str = "https://wbrewardapi.ictsbmwb.com"
    grievance_api_base_url: str = "https://wbgrievanceapi.ictsbmwb.com"
    dept_app_id: int = 1
    reward_api_key: str = Field(default="", validation_alias="xApiKey")
    grievance_api_key: str = Field(default="", validation_alias="X-API-KEY")
    dept_timeout_seconds: float = 20.0

    # ---- OpenAI ----
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    openai_embedding_dimensions: int = 1536

    # ---- RAG / Qdrant ----
    qdrant_url: str = ""  # empty -> embedded local Qdrant stored on disk
    qdrant_api_key: str = ""
    qdrant_local_path: str = str(BACKEND_DIR / "data" / "qdrant")
    knowledge_base_dir: str = str(PROJECT_DIR / "knowledge_base" / "documents")
    rag_chunk_tokens: int = 500
    rag_chunk_overlap: int = 80
    rag_top_k: int = 5
    rag_min_score: float = 0.12

    # ---- MSSQL (operational source of truth; read-only inspection only) ----
    mssql_odbc_connection_string: str = ""

    # ---- Security ----
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    session_ttl_minutes: int = 240
    chat_rate_limit_per_minute: int = 30
    max_upload_mb: float = 5.0

    @property
    def is_mock(self) -> bool:
        return self.department_api_mode.lower() != "live"

    @property
    def reward_url(self) -> str:
        return "http://mock-department" if self.is_mock else self.reward_api_base_url

    @property
    def grievance_url(self) -> str:
        return "http://mock-department" if self.is_mock else self.grievance_api_base_url

    @property
    def llm_enabled(self) -> bool:
        return bool(self.openai_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
