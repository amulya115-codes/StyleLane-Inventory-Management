"""Application configuration for StyleLane Fashion Inventory Management System.

Supports local development fallbacks (SQLite, in-memory TTL cache, local auth)
and production AWS services (RDS MySQL, ElastiCache Redis, SNS, Cognito).
"""

import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _load_dotenv_fallback(env_path: Path) -> None:
    """Load key=value pairs from .env if python-dotenv is unavailable or not yet loaded."""
    try:
        from dotenv import load_dotenv  # type: ignore

        load_dotenv(env_path)
        return
    except ImportError:
        pass

    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


_load_dotenv_fallback(BASE_DIR / ".env")


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    """Central configuration loaded from environment variables."""

    APP_NAME = "StyleLane"
    TAGLINE = "Where Fashion Meets Innovation"
    BASE_DIR = BASE_DIR

    FLASK_ENV = os.environ.get("FLASK_ENV", "development")
    DEBUG = _as_bool(os.environ.get("FLASK_DEBUG"), default=False)
    PORT = int(os.environ.get("PORT", "5000"))

    # Ephemeral secret fallback only for local dev when SECRET_KEY isn't configured
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

    # Database
    DB_BACKEND = os.environ.get("DB_BACKEND", "sqlite").strip().lower()
    SQLITE_DB_PATH = str(
        BASE_DIR / os.environ.get("SQLITE_DB_PATH", "database/stylelane.db")
    )
    RDS_HOST = os.environ.get("RDS_HOST", "localhost")
    RDS_PORT = int(os.environ.get("RDS_PORT", "3306"))
    RDS_USER = os.environ.get("RDS_USER", "stylelane_admin")
    RDS_PASSWORD = os.environ.get("RDS_PASSWORD", "")
    RDS_DB_NAME = os.environ.get("RDS_DB_NAME", "stylelane_db")

    # ElastiCache Redis
    USE_REDIS = _as_bool(os.environ.get("USE_REDIS"), default=False)
    REDIS_HOST = os.environ.get("REDIS_HOST", "localhost")
    REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))
    REDIS_PASSWORD = os.environ.get("REDIS_PASSWORD") or None
    REDIS_SSL = _as_bool(os.environ.get("REDIS_SSL"), default=False)
    CACHE_TTL_SECONDS = int(os.environ.get("CACHE_TTL_SECONDS", "120"))

    # AWS Core & SNS & Cognito
    AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")
    USE_AWS_SNS = _as_bool(os.environ.get("USE_AWS_SNS"), default=False)
    AWS_SNS_TOPIC_ARN = os.environ.get("AWS_SNS_TOPIC_ARN", "")

    USE_AWS_COGNITO = _as_bool(os.environ.get("USE_AWS_COGNITO"), default=False)
    COGNITO_USER_POOL_ID = os.environ.get("COGNITO_USER_POOL_ID", "")
    COGNITO_CLIENT_ID = os.environ.get("COGNITO_CLIENT_ID", "")
    COGNITO_CLIENT_SECRET = os.environ.get("COGNITO_CLIENT_SECRET", "")
    COGNITO_DOMAIN = os.environ.get("COGNITO_DOMAIN", "")

    LOW_STOCK_THRESHOLD = int(os.environ.get("LOW_STOCK_THRESHOLD", "10"))

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _as_bool(
        os.environ.get("SESSION_COOKIE_SECURE"), default=False
    )
