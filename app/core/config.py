"""Configuration management for the ingestion service."""
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # API Settings
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Ingestion Service"
    DEBUG: bool = True
    
    # Security
    API_KEY: str = "dev-api-key-123"  # Default for development
    REQUIRE_API_KEY: bool = False  # Set to False for development convenience
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_PER_MINUTE: int = 60
    
    # Database
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "ingestion_db"
    POSTGRES_HOST: str = "postgres"
    POSTGRES_PORT: int = 5432
    
    @property
    def DATABASE_URL(self) -> str:
        """Construct database URL from components."""
        return (
            f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )
    
    # Redis
    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    
    @property
    def REDIS_URL(self) -> str:
        """Construct Redis URL from components."""
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
    
    # Celery
    CELERY_BROKER_URL: Optional[str] = None
    CELERY_RESULT_BACKEND: Optional[str] = None
    
    @property
    def CELERY_BROKER(self) -> str:
        """Get Celery broker URL."""
        return self.CELERY_BROKER_URL or self.REDIS_URL
    
    @property
    def CELERY_BACKEND(self) -> str:
        """Get Celery result backend URL."""
        return self.CELERY_RESULT_BACKEND or self.REDIS_URL
    
    # Object Storage (MinIO)
    MINIO_ENDPOINT: str = "minio:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_SECURE: bool = False
    MINIO_BUCKET_NAME: str = "ingestion-storage"
    
    # Local Storage (fallback)
    LOCAL_STORAGE_PATH: str = "./storage"
    USE_LOCAL_STORAGE: bool = False  # Set to True to use local filesystem instead of MinIO
    PENDING_UPLOAD_PATH: str = "./storage/pending"  # Temp path for streaming uploads (shared volume)

    # Internal API (for worker to trigger WebSocket notifications)
    API_INTERNAL_URL: str = "http://api:8000"  # API base URL for worker callbacks (Docker: api service)
    INTERNAL_API_KEY: str = "internal-notify-key"  # Key for worker-to-API notification calls
    
    # Document Processing
    MAX_FILE_SIZE_MB: int = 50
    CHUNK_SIZE: int = 1000  # Characters per chunk
    CHUNK_OVERLAP: int = 200  # Overlap between chunks
    
    # PII Redaction
    ENABLE_PII_REDACTION: bool = True  # Enable PII redaction by default
    PII_REDACTION_REPLACEMENT: str = "[REDACTED]"  # Replacement text for redacted PII
    
    # HTTP Client
    HTTP_TIMEOUT: int = 60  # Some targets (e.g. blog.google) can be slow
    MAX_REDIRECTS: int = 5
    HTTP_USER_AGENT: str = "Neurova Ingestion Service (contact@neurova.com)"  # Required by SEC EDGAR
    
    # Logging
    LOG_LEVEL: str = "INFO"
    
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True
    )


settings = Settings()
