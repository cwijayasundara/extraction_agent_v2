"""
Configuration settings for the StateGraph-based document extraction system.
"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Base directory
BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    """Application settings."""

    # API Configuration
    APP_NAME: str = "Document Extraction Multi-Agent System"
    VERSION: str = "3.0.0"  # StateGraph pattern version
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    DEBUG: bool = True

    # LLM Configuration
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_TEMPERATURE: float = 0.0
    OPENAI_MAX_TOKENS: int = 4096
    OPENAI_REQUEST_TIMEOUT: int = 60  # seconds

    # LlamaParse Configuration
    LLAMA_CLOUD_API_KEY: str = os.getenv("LLAMA_CLOUD_API_KEY", "")
    LLAMA_CLOUD_PROJECT_ID: str = os.getenv("LLAMA_CLOUD_PROJECT_ID", "")
    LLAMA_CLOUD_ORG_ID: str = os.getenv("LLAMA_CLOUD_ORG_ID", "")
    LLAMA_PARSE_MODE: str = "parse_page_with_agent"
    LLAMA_PARSE_MODEL: str = "gemini-2.5-flash"

    # Directory Configuration
    BASE_DIR: Path = BASE_DIR
    PARSED_DIR: Path = BASE_DIR / "parsed"
    SCHEMA_DIR: Path = BASE_DIR / "schema"
    EXTRACTED_DIR: Path = BASE_DIR / "extracted"
    UPLOADS_DIR: Path = BASE_DIR / "uploads"
    DOCS_DIR: Path = BASE_DIR / "docs"

    # Database Configuration
    DATABASE_PATH: Path = BASE_DIR / "extractor.db"
    DATABASE_URL: str = f"sqlite:///{BASE_DIR}/extractor.db"

    # Agent Configuration
    MAX_ITERATIONS: int = 10
    AGENT_VERBOSE: bool = True

    # File Upload Configuration
    MAX_UPLOAD_SIZE: int = 50 * 1024 * 1024  # 50 MB
    ALLOWED_DOCUMENT_TYPES: list = [".pdf", ".doc", ".docx", ".jpg", ".jpeg", ".png"]
    ALLOWED_TEMPLATE_TYPES: list = [".csv", ".xlsx", ".xls"]

    class Config:
        env_file = ".env"
        case_sensitive = True


# Create settings instance
settings = Settings()


def ensure_directories():
    """Ensure all required directories exist."""
    directories = [
        settings.PARSED_DIR,
        settings.SCHEMA_DIR,
        settings.EXTRACTED_DIR,
        settings.UPLOADS_DIR,
    ]

    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)


def validate_settings():
    """Validate that all required settings are present."""
    required_keys = [
        "OPENAI_API_KEY",
        "LLAMA_CLOUD_API_KEY",
    ]

    missing_keys = []
    for key in required_keys:
        if not getattr(settings, key):
            missing_keys.append(key)

    if missing_keys:
        raise ValueError(
            f"Missing required environment variables: {', '.join(missing_keys)}"
        )


# Initialize directories on import
ensure_directories()
