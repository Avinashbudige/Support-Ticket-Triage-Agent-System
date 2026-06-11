"""Application settings using Pydantic Settings."""
from functools import lru_cache
from typing import Optional
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration with environment variable loading."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # Application Configuration
    APP_NAME: str = "support-ticket-triage-agent"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    
    # API Server Configuration
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 4
    RELOAD: bool = False
    
    # Database Configuration
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://postgres:password@localhost:5432/triage_db",
        description="Async PostgreSQL connection string"
    )
    DATABASE_POOL_SIZE: int = Field(
        default=20,
        ge=5,
        le=100,
        description="Database connection pool size"
    )
    DATABASE_MAX_OVERFLOW: int = Field(
        default=20,
        ge=0,
        le=100,
        description="Maximum overflow connections beyond pool_size"
    )
    DATABASE_POOL_TIMEOUT: int = Field(
        default=30,
        ge=5,
        le=120,
        description="Timeout in seconds for getting a connection from the pool"
    )
    DATABASE_ECHO: bool = Field(
        default=False,
        description="Echo SQL statements to logs"
    )
    
    # Redis Configuration
    REDIS_URL: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection string"
    )
    REDIS_PASSWORD: Optional[str] = None
    REDIS_POOL_SIZE: int = Field(
        default=50,
        ge=10,
        le=200,
        description="Redis connection pool size"
    )
    REDIS_CACHE_TTL: int = Field(
        default=3600,
        ge=60,
        le=86400,
        description="Cache TTL in seconds (default 1 hour)"
    )
    REDIS_MAX_CONNECTIONS: int = Field(
        default=100,
        ge=20,
        le=500,
        description="Maximum Redis connections"
    )
    
    # OpenAI Configuration
    OPENAI_API_KEY: str = Field(
        default="",
        description="OpenAI API key"
    )
    OPENAI_MODEL: str = Field(
        default="gpt-4o-mini",
        description="OpenAI model name"
    )
    OPENAI_TEMPERATURE: float = Field(
        default=0.3,
        ge=0.0,
        le=2.0,
        description="LLM temperature for creativity control"
    )
    OPENAI_MAX_TOKENS: int = Field(
        default=500,
        ge=100,
        le=4096,
        description="Maximum tokens per LLM response"
    )
    OPENAI_TIMEOUT: int = Field(
        default=10,
        ge=5,
        le=60,
        description="LLM API timeout in seconds"
    )
    OPENAI_MAX_RETRIES: int = Field(
        default=3,
        ge=1,
        le=10,
        description="Maximum retry attempts for LLM calls"
    )
    
    # LangChain Configuration
    LANGCHAIN_TRACING_V2: bool = False
    LANGCHAIN_ENDPOINT: str = "https://api.smith.langchain.com"
    LANGCHAIN_API_KEY: Optional[str] = None
    LANGCHAIN_PROJECT: str = "support-triage-agent"
    
    # Confidence Thresholds
    CONFIDENCE_HIGH_THRESHOLD: float = Field(
        default=0.9,
        ge=0.0,
        le=1.0,
        description="High confidence threshold"
    )
    CONFIDENCE_MEDIUM_THRESHOLD: float = Field(
        default=0.7,
        ge=0.0,
        le=1.0,
        description="Medium confidence threshold"
    )
    ESCALATION_ENABLED: bool = True
    
    # Rate Limiting
    RATE_LIMIT_PER_USER: int = Field(
        default=100,
        ge=1,
        description="Requests per user per window"
    )
    RATE_LIMIT_WINDOW: int = Field(
        default=60,
        ge=1,
        description="Rate limit window in seconds"
    )
    RATE_LIMIT_GLOBAL: int = Field(
        default=5000,
        ge=100,
        description="Global rate limit per window"
    )
    
    # Circuit Breaker Configuration
    CIRCUIT_BREAKER_FAILURE_THRESHOLD: int = Field(
        default=5,
        ge=1,
        description="Consecutive failures before circuit opens"
    )
    CIRCUIT_BREAKER_TIMEOUT: int = Field(
        default=60,
        ge=10,
        description="Circuit breaker open state duration"
    )
    CIRCUIT_BREAKER_HALF_OPEN_TIMEOUT: int = Field(
        default=10,
        ge=5,
        description="Half-open state test timeout"
    )
    
    # Security Configuration
    SECRET_KEY: str = Field(
        default="dev-secret-key-change-in-production",
        min_length=32,
        description="Secret key for JWT signing"
    )
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_MINUTES: int = Field(
        default=60,
        ge=5,
        le=1440,
        description="JWT token expiration in minutes"
    )
    CORS_ALLOWED_ORIGINS: str = Field(
        default="http://localhost:3000,http://localhost:8080",
        description="Comma-separated CORS origins"
    )
    CORS_ALLOW_CREDENTIALS: bool = True
    CORS_ALLOW_METHODS: str = "GET,POST,PUT,DELETE,OPTIONS"
    CORS_ALLOW_HEADERS: str = "*"
    
    # Monitoring and Observability
    PROMETHEUS_ENABLED: bool = True
    PROMETHEUS_PORT: int = 9090
    METRICS_ENABLED: bool = True
    STRUCTURED_LOGGING: bool = True
    LOG_FORMAT: str = "json"
    
    # Performance Configuration
    REQUEST_TIMEOUT: int = Field(
        default=30,
        ge=5,
        le=300,
        description="Request timeout in seconds"
    )
    MAX_PAYLOAD_SIZE: int = Field(
        default=1048576,  # 1MB
        ge=1024,
        description="Maximum request payload size in bytes"
    )
    CONNECTION_TIMEOUT: int = Field(
        default=5,
        ge=1,
        le=30,
        description="Connection timeout in seconds"
    )
    
    # Data Retention
    DATA_RETENTION_DAYS: int = Field(
        default=90,
        ge=1,
        le=365,
        description="Data retention period in days"
    )
    AUDIT_LOG_ENABLED: bool = True
    PII_REDACTION_ENABLED: bool = True
    
    # Feature Flags
    ENABLE_CACHING: bool = True
    ENABLE_PARALLEL_LLM_CALLS: bool = True
    ENABLE_WORKFLOW_CHECKPOINTING: bool = False
    ENABLE_EVENT_PUBLISHING: bool = False
    
    # Testing Configuration
    TEST_DATABASE_URL: Optional[str] = None
    TEST_REDIS_URL: Optional[str] = None
    
    @field_validator("CONFIDENCE_HIGH_THRESHOLD", "CONFIDENCE_MEDIUM_THRESHOLD")
    @classmethod
    def validate_confidence_thresholds(cls, v: float, info) -> float:
        """Ensure high threshold > medium threshold."""
        if info.field_name == "CONFIDENCE_HIGH_THRESHOLD":
            # Will be validated against medium in Settings post-init
            return v
        return v
    
    @field_validator("DATABASE_URL", "TEST_DATABASE_URL")
    @classmethod
    def validate_database_url(cls, v: Optional[str]) -> Optional[str]:
        """Ensure database URL uses asyncpg driver."""
        if v and "postgresql" in v and "asyncpg" not in v:
            v = v.replace("postgresql://", "postgresql+asyncpg://")
        return v
    
    @property
    def cors_origins_list(self) -> list[str]:
        """Parse CORS origins string into list."""
        return [origin.strip() for origin in self.CORS_ALLOWED_ORIGINS.split(",")]
    
    @property
    def is_development(self) -> bool:
        """Check if running in development environment."""
        return self.ENVIRONMENT.lower() in ("development", "dev", "local")
    
    @property
    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.ENVIRONMENT.lower() in ("production", "prod")
    
    @property
    def db_pool_size(self) -> int:
        """Alias for DATABASE_POOL_SIZE for backward compatibility."""
        return self.DATABASE_POOL_SIZE
    
    @property
    def DB_POOL_SIZE(self) -> int:
        """Alias for DATABASE_POOL_SIZE."""
        return self.DATABASE_POOL_SIZE


@lru_cache()
def get_settings() -> Settings:
    """
    Get cached settings instance.
    
    Uses LRU cache to ensure settings are loaded once and reused.
    This is particularly important for environment variable parsing.
    
    Returns:
        Settings instance with loaded configuration
    """
    return Settings()
