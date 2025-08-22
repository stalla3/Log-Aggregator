"""
Shared Pydantic models for the Distributed Log Aggregator.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Union
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, validator


class LogLevel(str, Enum):
    """Log levels supported by the system."""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARN = "WARN"
    ERROR = "ERROR"
    FATAL = "FATAL"


class LogEnvelope(BaseModel):
    """Log entry envelope with metadata and structured data."""
    
    id: UUID = Field(default_factory=uuid4, description="Unique log entry ID")
    tenant_id: str = Field(..., description="Tenant identifier")
    timestamp_utc: datetime = Field(default_factory=datetime.utcnow, description="Log timestamp in UTC")
    source_service: str = Field(..., description="Name of the service generating the log")
    level: LogLevel = Field(..., description="Log level")
    message: str = Field(..., description="Human-readable log message")
    fields: Dict[str, Union[str, int, float, bool, None]] = Field(
        default_factory=dict, 
        description="Structured log fields"
    )
    trace_id: Optional[str] = Field(None, description="Distributed tracing ID")
    span_id: Optional[str] = Field(None, description="Span ID for tracing")
    user_id: Optional[str] = Field(None, description="User ID if applicable")
    session_id: Optional[str] = Field(None, description="Session ID if applicable")
    
    # Metadata fields (added by the system)
    ingested_at: Optional[datetime] = Field(None, description="When the log was ingested")
    stream_id: Optional[str] = Field(None, description="Redis stream ID")
    index_name: Optional[str] = Field(None, description="OpenSearch index name")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            UUID: lambda v: str(v)
        }
        schema_extra = {
            "example": {
                "tenant_id": "default",
                "source_service": "web-api",
                "level": "INFO",
                "message": "User login successful",
                "fields": {
                    "user_id": "123",
                    "ip_address": "192.168.1.1",
                    "user_agent": "Mozilla/5.0...",
                    "response_time_ms": 45
                },
                "trace_id": "abc123",
                "user_id": "123"
            }
        }


class LogBatch(BaseModel):
    """Batch of log entries for bulk ingestion."""
    
    logs: List[LogEnvelope] = Field(..., description="List of log entries")
    batch_id: Optional[str] = Field(None, description="Optional batch identifier")
    
    @validator('logs')
    def validate_batch_size(cls, v):
        if len(v) > 5000:
            raise ValueError("Batch size cannot exceed 5000 logs")
        return v


class Tenant(BaseModel):
    """Tenant configuration and metadata."""
    
    id: str = Field(..., description="Unique tenant identifier")
    name: str = Field(..., description="Human-readable tenant name")
    api_key: str = Field(..., description="API key for authentication")
    rate_limit_per_minute: int = Field(default=1000, description="Rate limit per minute")
    rate_limit_burst: int = Field(default=100, description="Burst rate limit")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    is_active: bool = Field(default=True, description="Whether tenant is active")
    retention_days: int = Field(default=30, description="Log retention period in days")
    
    class Config:
        schema_extra = {
            "example": {
                "id": "default",
                "name": "Default Tenant",
                "api_key": "sk-1234567890abcdef",
                "rate_limit_per_minute": 1000,
                "rate_limit_burst": 100,
                "retention_days": 30
            }
        }


class SavedQuery(BaseModel):
    """Saved search query with scheduling and notifications."""
    
    id: UUID = Field(default_factory=uuid4)
    tenant_id: str = Field(..., description="Tenant this query belongs to")
    name: str = Field(..., description="Human-readable query name")
    description: Optional[str] = Field(None, description="Query description")
    query_string: str = Field(..., description="Lucene query string")
    schedule: Optional[str] = Field(None, description="Cron schedule for alerts")
    notification_webhook: Optional[str] = Field(None, description="Webhook URL for notifications")
    notification_email: Optional[str] = Field(None, description="Email for notifications")
    threshold: Optional[int] = Field(None, description="Alert threshold (number of results)")
    is_active: bool = Field(default=True, description="Whether query is active")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_run: Optional[datetime] = Field(None, description="Last time query was executed")
    
    class Config:
        schema_extra = {
            "example": {
                "tenant_id": "default",
                "name": "High Error Rate",
                "description": "Alert when error rate is high",
                "query_string": "level:ERROR",
                "schedule": "*/5 * * * *",
                "threshold": 10,
                "notification_webhook": "https://hooks.slack.com/..."
            }
        }


class SearchRequest(BaseModel):
    """Search request parameters."""
    
    q: str = Field(..., description="Lucene query string")
    tenant_id: str = Field(..., description="Tenant to search in")
    from_time: Optional[datetime] = Field(None, description="Start time for search")
    to_time: Optional[datetime] = Field(None, description="End time for search")
    level: Optional[LogLevel] = Field(None, description="Filter by log level")
    source_service: Optional[str] = Field(None, description="Filter by source service")
    size: int = Field(default=50, ge=1, le=1000, description="Number of results to return")
    page: int = Field(default=1, ge=1, description="Page number")
    sort: str = Field(default="timestamp_utc:desc", description="Sort order")
    
    class Config:
        schema_extra = {
            "example": {
                "q": "level:ERROR AND source_service:web-api",
                "tenant_id": "default",
                "from_time": "2024-01-01T00:00:00Z",
                "to_time": "2024-01-02T00:00:00Z",
                "size": 100,
                "page": 1
            }
        }


class SearchResponse(BaseModel):
    """Search response with results and metadata."""
    
    hits: List[LogEnvelope] = Field(..., description="Search results")
    total: int = Field(..., description="Total number of matching documents")
    took_ms: int = Field(..., description="Search execution time in milliseconds")
    page: int = Field(..., description="Current page number")
    size: int = Field(..., description="Page size")
    total_pages: int = Field(..., description="Total number of pages")
    
    class Config:
        schema_extra = {
            "example": {
                "hits": [],
                "total": 0,
                "took_ms": 15,
                "page": 1,
                "size": 50,
                "total_pages": 0
            }
        }


class HealthResponse(BaseModel):
    """Health check response."""
    
    status: str = Field(..., description="Service status")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    version: str = Field(..., description="Service version")
    uptime_seconds: float = Field(..., description="Service uptime in seconds")
    checks: Dict[str, str] = Field(default_factory=dict, description="Health check results")
    
    class Config:
        schema_extra = {
            "example": {
                "status": "healthy",
                "timestamp": "2024-01-01T00:00:00Z",
                "version": "1.0.0",
                "uptime_seconds": 3600.5,
                "checks": {
                    "database": "healthy",
                    "redis": "healthy",
                    "opensearch": "healthy"
                }
            }
        }


class IngestResponse(BaseModel):
    """Response for log ingestion requests."""
    
    batch_id: str = Field(..., description="Batch identifier")
    ingested_count: int = Field(..., description="Number of logs successfully ingested")
    failed_count: int = Field(default=0, description="Number of logs that failed ingestion")
    errors: List[str] = Field(default_factory=list, description="Error messages for failed logs")
    took_ms: int = Field(..., description="Processing time in milliseconds")
    
    class Config:
        schema_extra = {
            "example": {
                "batch_id": "batch_123",
                "ingested_count": 100,
                "failed_count": 0,
                "errors": [],
                "took_ms": 45
            }
        }


class StreamTailRequest(BaseModel):
    """Request for streaming log tail."""
    
    tenant_id: str = Field(..., description="Tenant to tail logs for")
    topic: Optional[str] = Field(default="app", description="Log topic to tail")
    since: Optional[datetime] = Field(None, description="Start tailing from this time")
    limit: Optional[int] = Field(default=100, ge=1, le=1000, description="Maximum number of logs to return")
    
    class Config:
        schema_extra = {
            "example": {
                "tenant_id": "default",
                "topic": "app",
                "since": "2024-01-01T00:00:00Z",
                "limit": 100
            }
        }
