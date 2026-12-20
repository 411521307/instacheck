from pydantic import Field, model_validator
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
    app_access_password: str | None = None
    app_auth_signing_secret: str | None = None
    auth_token_ttl_seconds: int = Field(default=3600, ge=300, le=86400)
    auth_login_attempts: int = Field(default=5, ge=1, le=100)
    auth_login_window_seconds: int = Field(default=900, ge=60, le=86400)
    auth_requests_per_minute: int = Field(default=60, ge=1, le=10000)
    auth_checks_per_hour: int = Field(default=30, ge=1, le=10000)
    cors_allowed_origins: str = ""
    database_path: str = "./factchecker.db"
    request_timeout_seconds: float = 8
    search_timeout_seconds: float = 10
    max_input_chars: int = 20000
    cache_ttl_seconds: int = 3600

    @model_validator(mode="after")
    def validate_auth_secrets(self):
        if bool(self.app_access_password) != bool(self.app_auth_signing_secret):
            raise ValueError("APP_ACCESS_PASSWORD and APP_AUTH_SIGNING_SECRET must be configured together")
        if self.app_access_password and len(self.app_access_password) < 12:
            raise ValueError("APP_ACCESS_PASSWORD must be at least 12 characters when hosted access is enabled")
        if self.app_auth_signing_secret and len(self.app_auth_signing_secret) < 32:
            raise ValueError("APP_AUTH_SIGNING_SECRET must be at least 32 characters")
        return self


settings = Settings()
