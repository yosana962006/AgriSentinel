"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List, Optional

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Centralized configuration for AgriSentinel backend and modular providers."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "AgriSentinel"
    api_v1_prefix: str = "/api/v1"

    jwt_secret_key: str = "dev-only-insecure-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 1440

    database_url: str = f"sqlite:///{(PROJECT_ROOT / 'data' / 'agrisentinel.db').as_posix()}"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Optional provider credentials (kept modular; never required for keyless startup)
    data_gov_in_api_key: Optional[str] = None
    cdse_username: Optional[str] = None
    cdse_password: Optional[str] = None
    planetary_computer_api_key: Optional[str] = None
    bhashini_user_id: Optional[str] = None
    bhashini_api_key: Optional[str] = None
    bhashini_pipeline_id: Optional[str] = None

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def optional_provider_status(self) -> dict[str, bool]:
        """Return configuration presence flags without exposing secret values."""
        return {
            "data_gov_in": bool(self.data_gov_in_api_key),
            "copernicus_cdse": bool(self.cdse_username and self.cdse_password),
            "planetary_computer": bool(self.planetary_computer_api_key),
            "bhashini": bool(self.bhashini_user_id and self.bhashini_api_key),
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
