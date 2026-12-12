"""Environment-driven settings for Pakistani Panorama backend."""

from __future__ import annotations

from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_DIR / ".env"), str(ROOT_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'panorama.db').as_posix()}"
    log_level: str = "INFO"

    # AI providers — Gemini = image recognition ONLY, Groq = chatbot ONLY
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-20b"

    # Restricted Google Maps JS key served only to authenticated map config clients
    google_maps_api_key: str = ""
    google_maps_map_id: str | None = None

    # Anonymous install token HMAC signing secret
    app_shared_secret: str = "dev-insecure-change-in-production"

    # Quotas, limits & timeouts
    rate_limit_recognize_per_day: int = 20
    rate_limit_chat_per_day: int = 60
    global_daily_recognize_limit: int = 500
    global_daily_chat_limit: int = 1500
    cache_ttl_hours: int = 720
    max_image_bytes: int = 2 * 1024 * 1024  # 2 MB
    provider_timeout_seconds: float = 25.0
    cors_origins: str = "*"

    @field_validator("gemini_model", "groq_model", mode="before")
    @classmethod
    def _clean_model_name(cls, value):
        if isinstance(value, str):
            return value.strip().removesuffix("\n").strip()
        return value

    # --- API key pools (auto-detected rotation) ---------------------------
    # First key: GEMINI_API_KEY; 2nd and beyond: GEMINI_API_KEY_1, _2, ...
    # Same scheme for GROQ_API_KEY and GOOGLE_MAPS_API_KEY. Add as many
    # as you like (0..n); the pool detects them automatically.
    def _pool(self, name: str, base_env: str, base_value: str):
        from .services.key_pool import get_pool

        return get_pool(
            name,
            base_env,
            fallback_value=base_value,
            env_files=(BACKEND_DIR / ".env", ROOT_DIR / ".env"),
        )

    @property
    def gemini_key_pool(self):
        return self._pool("gemini", "GEMINI_API_KEY", self.gemini_api_key)

    @property
    def groq_key_pool(self):
        return self._pool("groq", "GROQ_API_KEY", self.groq_api_key)

    @property
    def maps_key_pool(self):
        return self._pool("maps", "GOOGLE_MAPS_API_KEY", self.google_maps_api_key)

    @property
    def cors_origin_list(self) -> list[str]:
        raw = self.cors_origins.strip()
        if not raw or raw == "*":
            return ["*"]
        return [item.strip() for item in raw.split(",") if item.strip()]


settings = Settings()
