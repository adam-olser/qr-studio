import os
from typing import List, Union
from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Environment
    ENV: str = "development"
    DEBUG: bool = True

    # CORS
    # Proxies in front of the app that append to X-Forwarded-For (Render, Cloud Run: 1)
    TRUSTED_PROXY_HOPS: int = 1
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5173,http://localhost:5174,http://localhost:8080"

    # Redis
    REDIS_URL: str = "redis://localhost:6379"

    # File upload limits
    MAX_FILE_SIZE: int = 10 * 1024 * 1024  # 10MB
    ALLOWED_IMAGE_TYPES: List[str] = [
        "image/png",
        "image/jpeg",
        "image/jpg",
        "image/svg+xml",
    ]

    # QR generation limits
    MIN_QR_SIZE: int = 200
    MAX_QR_SIZE: int = 2048

    # Security
    SECRET_KEY: str = "your-secret-key-change-in-production"

    # Rate limiting
    RATE_LIMIT_REQUESTS: int = 200  # requests per minute
    RATE_LIMIT_WINDOW: int = 60  # seconds

    # QR generation rate limits
    QR_GENERATION_LIMIT: int = 120  # QR generations per minute
    URL_VALIDATION_LIMIT: int = 100  # URL validations per minute

    # Abuse protection settings
    ENABLE_ABUSE_PROTECTION: bool = True
    MAX_CONCURRENT_REQUESTS: int = 5  # per IP
    # Cost guard for free tiers: renders per process, all clients together. Cloud Run's
    # free 180k vCPU-seconds a month covers about 4000 one-second renders a day on two
    # instances; real renders take 0.1 to 1 s.
    COST_DAILY_QR_LIMIT: int = 2000
    COST_HOURLY_QR_LIMIT: int = 300
    DAILY_QR_LIMIT: int = 1000  # QR codes per day per IP
    HOURLY_QR_LIMIT: int = 100  # QR codes per hour per IP
    DAILY_API_LIMIT: int = 10000  # API calls per day per IP
    HOURLY_API_LIMIT: int = 1000  # API calls per hour per IP

    # Threat escalation thresholds
    BURST_REQUEST_THRESHOLD: int = 20  # requests in 10 seconds
    ERROR_RATE_THRESHOLD: float = 0.5  # 50% error rate
    LARGE_FILE_THRESHOLD: int = 10  # large files per minute

    # Block durations (in seconds)
    FIRST_BLOCK_DURATION: int = 300  # 5 minutes
    SECOND_BLOCK_DURATION: int = 900  # 15 minutes
    THIRD_BLOCK_DURATION: int = 3600  # 1 hour
    MAX_BLOCK_DURATION: int = 86400  # 24 hours

    # Admin access
    ADMIN_TOKEN: str = "change-this-admin-token-in-production"

    # Webhook Lab: where metadata events go. The URL is a secret (it contains the ingest key).
    # Empty (default) turns the hook off.
    WEBHOOK_LAB_INGEST_URL: str = ""
    WEBHOOK_LAB_TIMEOUT: float = 3.0  # seconds

    # Storage (for future use)
    AWS_BUCKET: str = ""
    AWS_REGION: str = "us-east-1"

    @property
    def cors_origins_list(self) -> List[str]:
        """Get CORS origins as a list"""
        if isinstance(self.CORS_ORIGINS, str):
            return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]
        return self.CORS_ORIGINS

    model_config = {
        "env_file": ".env",
        "case_sensitive": True,
        "json_schema_extra": {"env_parse_none_str": "null"},
    }


settings = Settings()
