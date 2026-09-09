"""Application configuration, sourced from environment variables / .env file."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

from . import __version__


class Settings(BaseSettings):
    """Runtime settings. Every field can be overridden with an env var of the
    same name (case-insensitive), or via a local ``.env`` file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        # Allow field names beginning with "model_" without pydantic warnings.
        protected_namespaces=(),
    )

    app_name: str = "AI Forest Fire & Smoke Detection API"
    version: str = __version__

    # "development" | "staging" | "production". Controls docs exposure and
    # whether error responses may include detail.
    environment: str = "development"

    # Path to the serialized scikit-learn model, relative to the backend/ dir.
    model_path: str = "forest_fire_model.pkl"

    # Comma-separated list of origins allowed by CORS.
    allowed_origins: str = "http://localhost:5173,http://localhost:3000,http://localhost:8000"

    log_level: str = "INFO"
    # Emit one-line JSON logs (for log aggregators) instead of plain text.
    json_logs: bool = False

    # Optional shared-secret auth. When non-empty, inference endpoints require
    # an "X-API-Key" header matching this value. Empty = open (dev default).
    api_key: str = ""

    # Per-client request budget for inference endpoints (slowapi syntax).
    rate_limit: str = "60/minute"

    @property
    def origins(self) -> list[str]:
        # A bare hostname (e.g. from a platform's service-discovery value) is
        # promoted to an https origin so CORS matching works out of the box.
        result = []
        for origin in self.allowed_origins.split(","):
            origin = origin.strip()
            if not origin:
                continue
            if origin != "*" and "://" not in origin:
                origin = f"https://{origin}"
            result.append(origin)
        return result

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    """Cached accessor so settings are parsed once per process."""
    return Settings()
