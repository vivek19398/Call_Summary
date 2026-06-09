"""Application configuration loaded from environment variables."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Config:
    APP_ENV = os.getenv("APP_ENV", "development").lower()
    SECRET_KEY = os.getenv("SECRET_KEY", "development-only-change-me")
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024
    OPENROUTER_API_KEY = (
        os.getenv("OPENROUTER_API_KEY")
        or os.getenv("OPENAI_API_KEY")
        or os.getenv("OPEN_AI")
    )
    OPENROUTER_BASE_URL = os.getenv(
        "OPENROUTER_BASE_URL",
        "https://openrouter.ai/api/v1",
    )
    OPENROUTER_MODEL = os.getenv(
        "OPENROUTER_MODEL",
        os.getenv("OPENAI_MODEL", "openai/gpt-5.4"),
    )
    OPENROUTER_EVALUATOR_MODEL = os.getenv(
        "OPENROUTER_EVALUATOR_MODEL",
        "google/gemini-2.5-flash",
    )
    DATA_ROOT = Path(os.getenv("DATA_ROOT", PROJECT_ROOT / "data"))
    PII_HASH_KEY = os.getenv("PII_HASH_KEY") or (
        SECRET_KEY if APP_ENV != "production" else ""
    )
    PII_ENCRYPTION_KEY = os.getenv("PII_ENCRYPTION_KEY") or (
        SECRET_KEY if APP_ENV != "production" else ""
    )
    PRODUCT_OWNER_ACCESS_KEY = os.getenv("PRODUCT_OWNER_ACCESS_KEY") or (
        "abc" if APP_ENV != "production" else ""
    )
    DEMO_QUERY_ACCESS = APP_ENV != "production"
    MAX_TRANSCRIPT_CHARS = 100_000
