from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/job_automation"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    LLM_MODEL: str = "llama3.2:3b"
    EMBED_MODEL: str = "nomic-embed-text"
    OLLAMA_NUM_CTX: int = 4096
    OLLAMA_EMBED_NUM_CTX: int = 2048
    OLLAMA_KEEP_ALIVE: str = "10m"
    OLLAMA_DISABLE_THINK: bool = False
    MATCH_THRESHOLD: int = 60
    MIN_MATCHES_BEFORE_REFINE: int = 3
    MAX_REFINE_RETRIES: int = 1
    RESUMES_OUTPUT_DIR: str = "data/resumes"
    INTERNAL_API_BASE_URL: str = "http://127.0.0.1:8000"
    CORS_ORIGINS: str = "http://localhost:3000"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


settings = Settings()
