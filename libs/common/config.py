"""
Configuration management for the Distributed Log Aggregator.

Uses Pydantic settings for environment variable loading and validation.
"""

import os
from typing import Optional

from pydantic import Field, validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Database Configuration
    postgres_url: str = Field(
        default="postgresql://postgres:postgres@localhost:5432/logs",
        env="POSTGRES_URL",
        description="PostgreSQL connection string"
    )
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        env="REDIS_URL",
        description="Redis connection string"
    )
    opensearch_url: str = Field(
        default="http://localhost:9200",
        env="OPENSEARCH_URL",
        description="OpenSearch connection string"
    )
    
    # Security Configuration
    jwt_secret: str = Field(
        default="your-super-secret-key-change-in-production",
        env="JWT_SECRET",
        description="JWT secret key"
    )
    default_tenant_api_key: Optional[str] = Field(
        default=None,
        env="DEFAULT_TENANT_API_KEY",
        description="API key for default tenant"
    )
    
    # Rate Limiting
    rate_limit_per_minute: int = Field(
        default=1000,
        env="RATE_LIMIT_PER_MINUTE",
        ge=1,
        description="Rate limit per minute"
    )
    rate_limit_burst: int = Field(
        default=100,
        env="RATE_LIMIT_BURST",
        ge=1,
        description="Burst rate limit"
    )
    
    # Service URLs
    dashboard_base_url: str = Field(
        default="http://localhost:3000",
        env="DASHBOARD_BASE_URL",
        description="Dashboard base URL"
    )
    ingest_api_url: str = Field(
        default="http://localhost:8000",
        env="INGEST_API_URL",
        description="Ingest API URL"
    )
    query_api_url: str = Field(
        default="http://localhost:8001",
        env="QUERY_API_URL",
        description="Query API URL"
    )
    
    # Indexer Configuration
    batch_size: int = Field(
        default=100,
        env="BATCH_SIZE",
        ge=1,
        le=10000,
        description="Batch size for processing"
    )
    flush_interval: int = Field(
        default=5,
        env="FLUSH_INTERVAL",
        ge=1,
        le=300,
        description="Flush interval in seconds"
    )
    
    # Consumer Group Settings
    consumer_group_name: str = Field(
        default="log-indexer",
        env="CONSUMER_GROUP_NAME",
        description="Redis consumer group name"
    )
    consumer_name: str = Field(
        default="indexer-1",
        env="CONSUMER_NAME",
        description="Redis consumer name"
    )
    
    # OpenSearch Configuration
    index_prefix: str = Field(
        default="logs",
        env="INDEX_PREFIX",
        description="Index name prefix"
    )
    index_shards: int = Field(
        default=1,
        env="INDEX_SHARDS",
        ge=1,
        le=100,
        description="Number of index shards"
    )
    index_replicas: int = Field(
        default=0,
        env="INDEX_REPLICAS",
        ge=0,
        le=10,
        description="Number of index replicas"
    )
    retention_days: int = Field(
        default=30,
        env="RETENTION_DAYS",
        ge=1,
        le=3650,
        description="Log retention period in days"
    )
    
    # Monitoring Configuration
    metrics_port: int = Field(
        default=8000,
        env="METRICS_PORT",
        ge=1024,
        le=65535,
        description="Prometheus metrics port"
    )
    log_level: str = Field(
        default="INFO",
        env="LOG_LEVEL",
        description="Log level"
    )
    
    # Development Configuration
    debug: bool = Field(
        default=False,
        env="DEBUG",
        description="Debug mode"
    )
    environment: str = Field(
        default="development",
        env="ENVIRONMENT",
        description="Environment name"
    )
    auto_reload: bool = Field(
        default=False,
        env="AUTO_RELOAD",
        description="Auto-reload for development"
    )
    
    # Performance Tuning
    max_workers: int = Field(
        default=4,
        env="MAX_WORKERS",
        ge=1,
        le=100,
        description="Maximum worker processes"
    )
    db_pool_size: int = Field(
        default=10,
        env="DB_POOL_SIZE",
        ge=1,
        le=100,
        description="Database connection pool size"
    )
    redis_pool_size: int = Field(
        default=20,
        env="REDIS_POOL_SIZE",
        ge=1,
        le=100,
        description="Redis connection pool size"
    )
    opensearch_pool_size: int = Field(
        default=10,
        env="OPENSEARCH_POOL_SIZE",
        ge=1,
        le=100,
        description="OpenSearch connection pool size"
    )
    
    # Timeout Settings
    request_timeout: int = Field(
        default=30,
        env="REQUEST_TIMEOUT",
        ge=1,
        le=300,
        description="Request timeout in seconds"
    )
    index_timeout: int = Field(
        default=60,
        env="INDEX_TIMEOUT",
        ge=1,
        le=300,
        description="Indexing timeout in seconds"
    )
    search_timeout: int = Field(
        default=30,
        env="SEARCH_TIMEOUT",
        ge=1,
        le=300,
        description="Search timeout in seconds"
    )
    
    # Feature Flags
    enable_alerts: bool = Field(
        default=True,
        env="ENABLE_ALERTS",
        description="Enable alerts functionality"
    )
    enable_exports: bool = Field(
        default=True,
        env="ENABLE_EXPORTS",
        description="Enable log exports"
    )
    enable_analytics: bool = Field(
        default=True,
        env="ENABLE_ANALYTICS",
        description="Enable analytics features"
    )
    enable_multi_tenancy: bool = Field(
        default=True,
        env="ENABLE_MULTI_TENANCY",
        description="Enable multi-tenancy"
    )
    
    # Optional Cloud Configuration
    aws_access_key_id: Optional[str] = Field(
        default=None,
        env="AWS_ACCESS_KEY_ID",
        description="AWS access key ID"
    )
    aws_secret_access_key: Optional[str] = Field(
        default=None,
        env="AWS_SECRET_ACCESS_KEY",
        description="AWS secret access key"
    )
    aws_region: Optional[str] = Field(
        default="us-east-1",
        env="AWS_REGION",
        description="AWS region"
    )
    s3_bucket: Optional[str] = Field(
        default=None,
        env="S3_BUCKET",
        description="S3 bucket for log exports"
    )
    
    # Email Configuration
    smtp_host: Optional[str] = Field(
        default=None,
        env="SMTP_HOST",
        description="SMTP host for email alerts"
    )
    smtp_port: Optional[int] = Field(
        default=587,
        env="SMTP_PORT",
        description="SMTP port"
    )
    smtp_username: Optional[str] = Field(
        default=None,
        env="SMTP_USERNAME",
        description="SMTP username"
    )
    smtp_password: Optional[str] = Field(
        default=None,
        env="SMTP_PASSWORD",
        description="SMTP password"
    )
    alert_email_from: Optional[str] = Field(
        default=None,
        env="ALERT_EMAIL_FROM",
        description="From email for alerts"
    )
    
    # Webhook Configuration
    default_webhook_url: Optional[str] = Field(
        default=None,
        env="DEFAULT_WEBHOOK_URL",
        description="Default webhook URL for alerts"
    )
    webhook_timeout: int = Field(
        default=30,
        env="WEBHOOK_TIMEOUT",
        ge=1,
        le=300,
        description="Webhook timeout in seconds"
    )
    
    @validator('log_level')
    def validate_log_level(cls, v):
        valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        if v.upper() not in valid_levels:
            raise ValueError(f'log_level must be one of {valid_levels}')
        return v.upper()
    
    @validator('environment')
    def validate_environment(cls, v):
        valid_environments = ['development', 'staging', 'production']
        if v.lower() not in valid_environments:
            raise ValueError(f'environment must be one of {valid_environments}')
        return v.lower()
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


# Global settings instance
settings = Settings()


def get_settings() -> Settings:
    """Get the global settings instance."""
    return settings


def reload_settings() -> None:
    """Reload settings from environment variables."""
    global settings
    settings = Settings()
