"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Runtime settings adhering to SRS constraints and security defaults."""

    app_name: str = "ResumeIQ - AI-Based Resume Analyzer and Job Matcher"
    app_version: str = "1.1.0"
    api_prefix: str = "/api"

    # MongoDB configuration (set via .env / environment variables)
    mongodb_username: str = ""
    mongodb_password: str = ""
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db_name: str = "resumeiq"
    use_mongomock: bool = False

    # Storage outside web root (NFR-S5)
    upload_dir: str = str(BASE_DIR / "storage" / "resumes")
    max_resume_size_bytes: int = 5 * 1024 * 1024  # 5 MB (FR-2.1)
    max_resume_versions: int = 5  # BR-1 / FR-2.5

    # Auth & Security (FR-1.3, NFR-S2, NFR-S5)
    jwt_secret_key: str = "dev-secret-key-change-in-production-32bytes"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60  # FR-1.3 default validity 60 minutes
    bcrypt_rounds: int = 12  # NFR-S2 cost factor 12 or more
    max_failed_logins: int = 5  # FR-1.8
    lockout_minutes: int = 15  # FR-1.8
    reset_token_minutes: int = 15  # FR-1.5
    file_encryption_key: str = ""

    # Async / Cache
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"
    use_celery: bool = False

    # NLP / Embedding model
    sbert_model_name: str = "all-MiniLM-L6-v2"
    enable_sbert: bool = False

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://localhost"
    frontend_host: str = ""

    # Rate limiting (NFR-S6)
    rate_limit_enabled: bool = True

    model_config = SettingsConfigDict(env_file=str(BASE_DIR / ".env"), extra="ignore")


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    settings = Settings()
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    Path(BASE_DIR / "storage").mkdir(parents=True, exist_ok=True)
    return settings
