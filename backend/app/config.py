"""Application configuration settings."""
from pydantic_settings import BaseSettings
from functools import lru_cache
import os


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Application
    APP_NAME: str = "M-Pesa Statement Analyzer"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    
    # Database (SQLite for POC, PostgreSQL for production)
    DATABASE_URL: str = "sqlite:///./mpesa_analyzer.db"
    
    # File Upload
    UPLOAD_DIR: str = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "uploads")
    MAX_FILE_SIZE: int = 10 * 1024 * 1024  # 10MB
    ALLOWED_EXTENSIONS: set = {".pdf"}
    
    # CORS
    CORS_ORIGINS: list = ["http://localhost:8000", "http://127.0.0.1:8000", "http://localhost:5500"]
    
    # OpenAI API
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o"
    
    class Config:
        env_file = ".env"
        extra = "allow"


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()
