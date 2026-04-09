from dataclasses import dataclass
import os


def _as_bool(v: str | None, default: bool = False) -> bool:
    if v is None:
        return default
    return v.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    app_name: str = os.getenv("APP_NAME", "Supervisor Incident Platform")
    app_version: str = os.getenv("APP_VERSION", "1.0.0")
    debug: bool = _as_bool(os.getenv("DEBUG"), False)
    database_url: str = os.getenv("DATABASE_URL", "postgresql+psycopg://aiops:aiops_password@postgres:5432/ai_incident_db")
    ingest_token: str = os.getenv("INGEST_TOKEN", "change-me-ingest-token")
    agent_secret: str = os.getenv("AGENT_SECRET", "change-me-agent-secret")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    cors_origins: str = os.getenv("BACKEND_CORS_ORIGINS", "*")


settings = Settings()
