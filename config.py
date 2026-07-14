"""
config.py
=========
Centralized application configuration using Pydantic Settings.

All environment variables are loaded once here and exposed via a cached
`get_settings()` accessor so the rest of the application never touches
`os.environ` directly. This keeps configuration a single source of truth
and makes the app easy to test (settings can be overridden/mocked).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly typed application settings, populated from environment
    variables / a local .env file."""

    # --- OpenAI -------------------------------------------------------
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    openai_temperature: float = 0.3
    openai_use_responses_api: bool = True

    # --- Application ----------------------------------------------------
    app_name: str = "AI Research Assistant"
    app_env: str = "development"
    app_debug: bool = True
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    # --- Database ---------------------------------------------------------
    database_path: str = "./data/app.db"

    # --- CORS ---------------------------------------------------------------
    cors_origins: str = "http://localhost:8000,http://127.0.0.1:8000"

    # --- Tools ---------------------------------------------------------------
    serpapi_api_key: str = ""

    # --- Agent ---------------------------------------------------------------
    agent_max_iterations: int = 6
    agent_verbose: bool = False

    # --- Logging ---------------------------------------------------------------
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def database_dir(self) -> Path:
        return Path(self.database_path).resolve().parent


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (loaded once per process)."""
    settings = Settings()
    settings.database_dir.mkdir(parents=True, exist_ok=True)
    return settings
