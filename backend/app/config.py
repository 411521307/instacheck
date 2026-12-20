from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")
    llm_provider: str = "mock"
    gemini_api_key: str | None = None
    groq_api_key: str | None = None
    gemini_model: str = "gemini-3.1-flash-lite"
    gemini_thinking_level: str | None = "LOW"
    groq_model: str = "llama-3.3-70b-versatile"
    google_fact_check_api_key: str | None = None
    database_path: str = "./factchecker.db"
    request_timeout_seconds: float = 8
    search_timeout_seconds: float = 10
    max_input_chars: int = 20000
    cache_ttl_seconds: int = 3600


settings = Settings()
