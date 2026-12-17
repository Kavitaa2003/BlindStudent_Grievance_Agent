"""
Central configuration. Nothing here references a paid cloud LLM.
All AI processing is local (Ollama) with a rule-based fallback.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    mongo_uri: str = "mongodb://localhost:27017"
    mongo_db_name: str = "grievance_ai_agent"

    jwt_secret: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440

    llm_provider: str = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"
    llm_timeout_seconds: int = 20

    upload_dir: str = "./uploads"
    max_upload_mb: int = 10

    frontend_origin: str = "http://localhost:5173"


settings = Settings()
