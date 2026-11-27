"""Konfigurasi aplikasi (pydantic-settings).

Semua nilai dibaca dari environment variable. Tidak ada rahasia hard-coded.
Lihat 03_ARCHITECTURE.md §8 dan 11_REPO_SETUP.md §3 untuk daftar variabel.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Konfigurasi terpusat. Nama field dipetakan otomatis dari env (case-insensitive)."""

    # --- Database ---
    database_url: str = "postgresql+psycopg://phishlens:change_me_local_only@db:5432/phishlens"

    # --- API ---
    cors_origins: str = "http://localhost:3000"
    log_level: str = "INFO"
    max_eml_bytes: int = 2_097_152
    rate_limit_per_minute: int = 30

    # --- Analisis (WHOIS/TLS lewat safe_net) ---
    enable_active_checks: bool = True
    enable_redirect_expand: bool = False
    active_check_timeout_seconds: int = 4

    # --- ML ---
    # Kosong = backend/ml/artifacts (lihat app/ml_runtime.py).
    ml_artifacts_dir: str = ""

    # --- LLM (opsional) ---
    llm_provider: str = "none"  # none | gemini | groq | anthropic | ollama
    llm_model: str = ""
    llm_api_key: str = ""
    ollama_base_url: str = "http://host.docker.internal:11434"
    llm_timeout_seconds: int = 15

    # env_file: coba .env di cwd (docker / backend) lalu ../.env (dev dari folder backend).
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        """CORS_ORIGINS berupa string dipisah koma -> daftar origin."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Cache settings agar env dibaca sekali per proses."""
    return Settings()
