import os
from pathlib import Path
from urllib.parse import quote_plus
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    """Application configuration loaded from environment variables."""

    BASE_DIR = BASE_DIR
    SECRET_KEY = os.getenv(
        "SECRET_KEY", "medfind-dev-fallback-secret-change-in-production"
    )
    DEBUG = _as_bool(os.getenv("FLASK_DEBUG"), False)

    # Session Cookie Security
    IS_RAILWAY = bool(os.getenv("RAILWAY_ENVIRONMENT") or os.getenv("RAILWAY_PUBLIC_DOMAIN"))
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _as_bool(
        os.getenv("SESSION_COOKIE_SECURE"), IS_RAILWAY
    )
    PERMANENT_SESSION_LIFETIME_SECONDS = 60 * 60 * 8  # 8 hours

    # Database Settings (supports standard DB_*, Railway MYSQL_URL / DATABASE_URL, or MYSQL*)
    DB_BACKEND = os.getenv("DB_BACKEND", "mysql").strip().lower()
    DB_HOST = (os.getenv("MYSQLHOST") or os.getenv("DB_HOST", "127.0.0.1")).strip()
    DB_PORT = int(os.getenv("MYSQLPORT") or os.getenv("DB_PORT", "3306"))
    DB_NAME = (os.getenv("MYSQLDATABASE") or os.getenv("DB_NAME", "medicine_finder_db")).strip()
    DB_USER = (os.getenv("MYSQLUSER") or os.getenv("DB_USER", "root")).strip()
    DB_PASSWORD = os.getenv("MYSQLPASSWORD") or os.getenv("DB_PASSWORD", "")
    MYSQL_URL = (os.getenv("MYSQL_URL") or os.getenv("DATABASE_URL") or "").strip()
    MYSQL_DRIVER = os.getenv("MYSQL_DRIVER", "mysql+mysqlconnector").strip()

    ALLOW_SQLITE_DEV_FALLBACK = _as_bool(
        os.getenv("ALLOW_SQLITE_DEV_FALLBACK"), not IS_RAILWAY
    )
    SQLITE_DB_PATH = str(
        BASE_DIR / os.getenv("SQLITE_DB_PATH", "instance/medfind_dev.db")
    )

    # Stock staleness threshold (days)
    STOCK_STALE_DAYS = int(os.getenv("STOCK_STALE_DAYS", "7"))

    # Google Maps API Key (never exposed in JS if empty/placeholder)
    GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "").strip()

    @classmethod
    def get_mysql_uri(cls) -> str:
        if cls.MYSQL_URL:
            url = cls.MYSQL_URL
            if url.startswith("mysql://"):
                url = f"{cls.MYSQL_DRIVER}://{url[len('mysql://'):]}"
            elif url.startswith("mysql+pymysql://") and cls.MYSQL_DRIVER != "mysql+pymysql":
                url = f"{cls.MYSQL_DRIVER}://{url[len('mysql+pymysql://'):]}"
            if "charset=" not in url:
                url += "&charset=utf8mb4" if "?" in url else "?charset=utf8mb4"
            return url
        encoded_user = quote_plus(cls.DB_USER)
        encoded_pwd = quote_plus(cls.DB_PASSWORD)
        auth = f"{encoded_user}:{encoded_pwd}" if cls.DB_PASSWORD else encoded_user
        return (
            f"{cls.MYSQL_DRIVER}://{auth}@{cls.DB_HOST}:{cls.DB_PORT}/{cls.DB_NAME}"
            "?charset=utf8mb4"
        )

    @classmethod
    def get_sqlite_uri(cls, custom_path: str | None = None) -> str:
        path = Path(custom_path or cls.SQLITE_DB_PATH)
        path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{path.as_posix()}"

    @classmethod
    def is_google_maps_enabled(cls) -> bool:
        key = cls.GOOGLE_MAPS_API_KEY
        if not key:
            return False
        placeholders = ("your_", "replace", "example", "changeme")
        return not any(p in key.lower() for p in placeholders)
