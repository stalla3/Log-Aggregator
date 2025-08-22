"""
Unit tests for common models.
"""

import pytest
from datetime import datetime
from uuid import UUID

from libs.common.models import (
    LogEnvelope, LogBatch, Tenant, SavedQuery,
    SearchRequest, SearchResponse, HealthResponse
)


class TestLogEnvelope:
    """Test LogEnvelope model."""

    def test_create_log_envelope(self):
        """Test creating a log envelope with required fields."""
        log = LogEnvelope(
            tenant_id="test-tenant",
            source_service="test-service",
            level="INFO",
            message="Test log message"
        )
        
        assert log.tenant_id == "test-tenant"
        assert log.source_service == "test-service"
        assert log.level == "INFO"
        assert log.message == "Test log message"
        assert log.id is not None
        assert log.timestamp_utc is not None

    def test_log_envelope_with_optional_fields(self):
        """Test creating a log envelope with optional fields."""
        log = LogEnvelope(
            tenant_id="test-tenant",
            source_service="test-service",
            level="ERROR",
            message="Error message",
            trace_id="trace-123",
            span_id="span-456",
            user_id="user-789",
            fields={"key": "value", "number": 42}
        )
        
        assert log.trace_id == "trace-123"
        assert log.span_id == "span-456"
        assert log.user_id == "user-789"
        assert log.fields["key"] == "value"
        assert log.fields["number"] == 42

    def test_log_envelope_defaults(self):
        """Test that default values are set correctly."""
        log = LogEnvelope(
            tenant_id="test-tenant",
            source_service="test-service",
            level="INFO",
            message="Test message"
        )
        
        assert isinstance(log.id, UUID)
        assert isinstance(log.timestamp_utc, datetime)
        assert log.ingested_at is None
        assert log.stream_id is None
        assert log.index_name is None


class TestLogBatch:
    """Test LogBatch model."""

    def test_create_log_batch(self):
        """Test creating a log batch."""
        logs = [
            LogEnvelope(
                tenant_id="test-tenant",
                source_service="test-service",
                level="INFO",
                message="Log 1"
            ),
            LogEnvelope(
                tenant_id="test-tenant",
                source_service="test-service",
                level="WARN",
                message="Log 2"
            )
        ]
        
        batch = LogBatch(logs=logs)
        assert len(batch.logs) == 2
        assert batch.batch_id is None

    def test_log_batch_with_batch_id(self):
        """Test creating a log batch with batch ID."""
        logs = [
            LogEnvelope(
                tenant_id="test-tenant",
                source_service="test-service",
                level="INFO",
                message="Test log"
            )
        ]
        
        batch = LogBatch(logs=logs, batch_id="batch-123")
        assert batch.batch_id == "batch-123"

    def test_log_batch_size_validation(self):
        """Test that batch size validation works."""
        # Create a large batch that should fail validation
        logs = [
            LogEnvelope(
                tenant_id="test-tenant",
                source_service="test-service",
                level="INFO",
                message=f"Log {i}"
            )
            for i in range(5001)  # Exceeds limit of 5000
        ]
        
        with pytest.raises(ValueError, match="Batch size cannot exceed 5000 logs"):
            LogBatch(logs=logs)


class TestTenant:
    """Test Tenant model."""

    def test_create_tenant(self):
        """Test creating a tenant."""
        tenant = Tenant(
            id="test-tenant",
            name="Test Tenant",
            api_key="sk-test123"
        )
        
        assert tenant.id == "test-tenant"
        assert tenant.name == "Test Tenant"
        assert tenant.api_key == "sk-test123"
        assert tenant.rate_limit_per_minute == 1000
        assert tenant.rate_limit_burst == 100
        assert tenant.is_active is True
        assert tenant.retention_days == 30

    def test_tenant_with_custom_settings(self):
        """Test creating a tenant with custom settings."""
        tenant = Tenant(
            id="custom-tenant",
            name="Custom Tenant",
            api_key="sk-custom456",
            rate_limit_per_minute=500,
            rate_limit_burst=50,
            retention_days=60
        )
        
        assert tenant.rate_limit_per_minute == 500
        assert tenant.rate_limit_burst == 50
        assert tenant.retention_days == 60


class TestSavedQuery:
    """Test SavedQuery model."""

    def test_create_saved_query(self):
        """Test creating a saved query."""
        query = SavedQuery(
            tenant_id="test-tenant",
            name="Test Query",
            query_string="level:ERROR"
        )
        
        assert query.tenant_id == "test-tenant"
        assert query.name == "Test Query"
        assert query.query_string == "level:ERROR"
        assert query.is_active is True
        assert query.description is None
        assert query.schedule is None

    def test_saved_query_with_all_fields(self):
        """Test creating a saved query with all fields."""
        query = SavedQuery(
            tenant_id="test-tenant",
            name="Alert Query",
            description="Monitor error rates",
            query_string="level:ERROR AND service:web-api",
            schedule="*/5 * * * *",
            notification_webhook="https://hooks.slack.com/test",
            notification_email="admin@test.com",
            threshold=10,
            is_active=False
        )
        
        assert query.description == "Monitor error rates"
        assert query.schedule == "*/5 * * * *"
        assert query.notification_webhook == "https://hooks.slack.com/test"
        assert query.notification_email == "admin@test.com"
        assert query.threshold == 10
        assert query.is_active is False


class TestSearchRequest:
    """Test SearchRequest model."""

    def test_create_search_request(self):
        """Test creating a search request."""
        request = SearchRequest(
            q="level:ERROR",
            tenant_id="test-tenant"
        )
        
        assert request.q == "level:ERROR"
        assert request.tenant_id == "test-tenant"
        assert request.size == 50
        assert request.page == 1
        assert request.sort == "timestamp_utc:desc"

    def test_search_request_with_filters(self):
        """Test creating a search request with filters."""
        from datetime import datetime
        
        request = SearchRequest(
            q="level:ERROR",
            tenant_id="test-tenant",
            from_time=datetime(2024, 1, 1),
            to_time=datetime(2024, 1, 2),
            level="ERROR",
            source_service="web-api",
            size=100,
            page=2
        )
        
        assert request.from_time == datetime(2024, 1, 1)
        assert request.to_time == datetime(2024, 1, 2)
        assert request.level == "ERROR"
        assert request.source_service == "web-api"
        assert request.size == 100
        assert request.page == 2


class TestSearchResponse:
    """Test SearchResponse model."""

    def test_create_search_response(self):
        """Test creating a search response."""
        response = SearchResponse(
            hits=[],
            total=0,
            took_ms=15,
            page=1,
            size=50,
            total_pages=0
        )
        
        assert response.hits == []
        assert response.total == 0
        assert response.took_ms == 15
        assert response.page == 1
        assert response.size == 50
        assert response.total_pages == 0


class TestHealthResponse:
    """Test HealthResponse model."""

    def test_create_health_response(self):
        """Test creating a health response."""
        response = HealthResponse(
            status="healthy",
            version="1.0.0",
            uptime_seconds=3600.5,
            checks={
                "database": "healthy",
                "redis": "healthy"
            }
        )
        
        assert response.status == "healthy"
        assert response.version == "1.0.0"
        assert response.uptime_seconds == 3600.5
        assert response.checks["database"] == "healthy"
        assert response.checks["redis"] == "healthy"
        assert response.timestamp is not None
