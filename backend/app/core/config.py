from functools import lru_cache
from pathlib import Path
import socket
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = Path(__file__).resolve().parents[2]


def normalize_sqlalchemy_url(url: str) -> str:
    """Ensure Postgres URLs use the installed psycopg v3 SQLAlchemy dialect."""
    cleaned = url.strip().strip('"').strip("'")
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://"):]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://"):]
    return cleaned


def resolve_postgres_connect_args(url: str) -> Dict[str, Any]:
    """Fallback DNS lookup via dnspython if local OS DNS refuses a Neon hostname."""
    parsed = urlparse(url)
    host = parsed.hostname
    if not host or url.startswith("sqlite"):
        return {}
    port = parsed.port or 5432
    try:
        socket.getaddrinfo(host, port)
        return {}
    except socket.gaierror:
        try:
            import dns.resolver

            resolver = dns.resolver.Resolver(configure=False)
            resolver.nameservers = ["8.8.8.8", "1.1.1.1"]
            answer = resolver.resolve(host, "A")
            return {"hostaddr": str(answer[0])}
        except Exception:
            return {}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(PROJECT_ROOT / ".env.local")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "BedFlow AI"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "bedflow-ai-local-dev-secret-key-please-override-in-production-64b"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    HOSPITAL_TIMEZONE: str = "UTC"

    # Neon / Postgres URLs (.env.local takes precedence; falls back to local SQLite)
    DATABASE_URL: str = f"sqlite:///{(BACKEND_ROOT / 'bedflow_local.db').as_posix()}"
    DATABASE_URL_UNPOOLED: Optional[str] = None
    NEON_BRANCH: Optional[str] = None
    NEON_BRANCH_ID: Optional[str] = None

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    CORS_ORIGIN_REGEX: Optional[str] = r"^https://[a-zA-Z0-9-]+\.vercel\.app$"

    ML_ARTIFACTS_DIR: str = str(PROJECT_ROOT / "ml" / "models")
    ML_DATASETS_DIR: str = str(PROJECT_ROOT / "ml" / "datasets")
    MIN_RECORDS_FOR_ML: int = 60

    RATE_LIMIT_PER_MINUTE: int = 240
    LOGIN_RATE_LIMIT_PER_MINUTE: int = 30

    @property
    def sqlalchemy_database_url(self) -> str:
        """Pooled database URL for application runtime traffic."""
        return normalize_sqlalchemy_url(self.DATABASE_URL)

    @property
    def sqlalchemy_migration_url(self) -> str:
        """Direct (unpooled) database URL for Alembic schema migrations."""
        raw = self.DATABASE_URL_UNPOOLED or self.DATABASE_URL
        return normalize_sqlalchemy_url(raw)

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.sqlalchemy_database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()
