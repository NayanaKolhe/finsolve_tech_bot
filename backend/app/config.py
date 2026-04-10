from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Always resolve .env relative to this file (backend/.env)
_ENV_FILE = Path(__file__).parent.parent / ".env"

# Fixed data directory — one level above backend/
_DATA_DIR = Path(__file__).parent.parent.parent / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Database
    DB_HOST: str
    DB_PORT: int
    DB_USER: str
    DB_PASSWORD: str
    DB_NAME: str

    # Qdrant — use local embedded storage by default (no Docker/server needed)
    # Set QDRANT_HOST to a hostname to connect to a remote Qdrant server instead
    QDRANT_HOST: str = ""
    QDRANT_PORT: int = 6333
    QDRANT_LOCAL_PATH: str = str(Path(__file__).parent.parent.parent / "qdrant_storage")

    # Groq
    GROQ_API_KEY: str = ""

    # JWT
    SECRET_KEY: str = "change-this-secret-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    # Fixed data directory (documents are read from here, not uploaded)
    DATA_DIR: str = str(_DATA_DIR)

    # App
    APP_ENV: str = "development"
    DEBUG: bool = True
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]


settings = Settings()
