"""
Ingest API service for the Distributed Log Aggregator.

Receives logs from services, validates them, applies rate limiting,
and writes them to Redis Streams for processing.
"""

import asyncio
import time
import uuid
from datetime import datetime
from typing import List

import aioredis
import structlog
from fastapi import FastAPI, HTTPException, Depends, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import Counter, Histogram, generate_latest
from starlette_exporter import PrometheusMiddleware

from libs.common.auth import get_current_tenant, RateLimiter, get_rate_limit_headers
from libs.common.config import get_settings
from libs.common.database import init_database_async, check_database_health
from libs.common.models import LogEnvelope, LogBatch, IngestResponse

# Configure logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()

# Create FastAPI app
app = FastAPI(
    title="Log Aggregator - Ingest API",
    description="API for ingesting logs into the distributed log aggregation system",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add middleware
app.add_middleware(PrometheusMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Prometheus metrics
INGEST_REQUESTS = Counter(
    "ingest_requests_total",
    "Total number of ingest requests",
    ["tenant_id", "status"]
)

INGEST_LOGS = Counter(
    "ingest_logs_total",
    "Total number of logs ingested",
    ["tenant_id", "level"]
)

INGEST_DURATION = Histogram(
    "ingest_duration_seconds",
    "Time spent processing ingest requests",
    ["tenant_id"]
)

# Global variables
settings = get_settings()
redis_client: aioredis.Redis = None


@app.on_event("startup")
async def startup_event():
    """Initialize services on startup."""
    global redis_client
    
    logger.info("Starting Ingest API service")
    
    # Initialize database
    await init_database_async()
    
    # Initialize Redis connection
    redis_client = aioredis.from_url(
        settings.redis_url,
        encoding="utf-8",
        decode_responses=True,
        max_connections=settings.redis_pool_size
    )
    
    # Test Redis connection
    try:
        await redis_client.ping()
        logger.info("Redis connection established")
    except Exception as e:
        logger.error("Failed to connect to Redis", error=str(e))
        raise
    
    logger.info("Ingest API service started successfully")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    global redis_client
    
    logger.info("Shutting down Ingest API service")
    
    if redis_client:
        await redis_client.close()
    
    logger.info("Ingest API service shutdown complete")


@app.get("/healthz")
async def health_check():
    """Health check endpoint."""
    start_time = time.time()
    
    # Check Redis health
    redis_healthy = False
    try:
        await redis_client.ping()
        redis_healthy = True
    except Exception:
        pass
    
    # Check database health
    db_healthy = await check_database_health()
    
    # Determine overall health
    overall_healthy = redis_healthy and db_healthy
    
    health_status = {
        "status": "healthy" if overall_healthy else "unhealthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "ingest-api",
        "version": "1.0.0",
        "uptime_seconds": time.time() - start_time,
        "checks": {
            "redis": "healthy" if redis_healthy else "unhealthy",
            "database": "healthy" if db_healthy else "unhealthy"
        }
    }
    
    status_code = 200 if overall_healthy else 503
    return JSONResponse(content=health_status, status_code=status_code)


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint."""
    return Response(content=generate_latest(), media_type="text/plain")


@app.post("/v1/logs", response_model=IngestResponse)
async def ingest_logs(
    request: Request,
    logs: List[LogEnvelope],
    tenant_id: str = Depends(get_current_tenant)
):
    """
    Ingest a batch of logs.
    
    Accepts up to 5,000 logs per request. Each log is validated,
    rate limited, and written to Redis Streams for processing.
    """
    start_time = time.time()
    
    # Validate batch size
    if len(logs) > 5000:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Batch size cannot exceed 5000 logs"
        )
    
    # Check rate limiting
    rate_limiter = RateLimiter(
        redis_client,
        tenant_id,
        settings.rate_limit_per_minute,
        settings.rate_limit_burst
    )
    
    if not await rate_limiter.is_allowed():
        remaining = await rate_limiter.get_remaining()
        reset_time = await rate_limiter.get_reset_time()
        
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
            headers={
                "X-RateLimit-Limit": str(rate_limiter.limit_per_minute),
                "X-RateLimit-Remaining": str(remaining),
                "X-RateLimit-Reset": str(reset_time),
                "Retry-After": str(60 - (int(time.time()) % 60))
            }
        )
    
    # Generate batch ID
    batch_id = f"batch_{uuid.uuid4().hex[:8]}"
    
    # Process logs
    ingested_count = 0
    failed_count = 0
    errors = []
    
    try:
        # Add metadata to logs
        for log in logs:
            log.tenant_id = tenant_id
            log.ingested_at = datetime.utcnow()
            
            # Validate log
            try:
                # Additional validation could go here
                pass
            except Exception as e:
                failed_count += 1
                errors.append(f"Log validation failed: {str(e)}")
                continue
            
            # Write to Redis Stream
            try:
                stream_key = f"logs:{tenant_id}:app"
                stream_data = {
                    "id": str(log.id),
                    "tenant_id": log.tenant_id,
                    "timestamp_utc": log.timestamp_utc.isoformat(),
                    "source_service": log.source_service,
                    "level": log.level,
                    "message": log.message,
                    "fields": str(log.fields),
                    "trace_id": log.trace_id or "",
                    "span_id": log.span_id or "",
                    "user_id": log.user_id or "",
                    "session_id": log.session_id or "",
                    "ingested_at": log.ingested_at.isoformat()
                }
                
                # Add to Redis Stream
                stream_id = await redis_client.xadd(
                    stream_key,
                    stream_data,
                    maxlen=10000  # Keep last 10k entries
                )
                
                # Store metadata for tracking
                metadata_key = f"log_metadata:{stream_id}"
                await redis_client.hset(
                    metadata_key,
                    mapping={
                        "tenant_id": tenant_id,
                        "stream_id": stream_id,
                        "status": "ingested",
                        "ingested_at": log.ingested_at.isoformat()
                    }
                )
                
                # Set expiry on metadata
                await redis_client.expire(metadata_key, 86400 * 7)  # 7 days
                
                ingested_count += 1
                
                # Update metrics
                INGEST_LOGS.labels(tenant_id=tenant_id, level=log.level).inc()
                
            except Exception as e:
                failed_count += 1
                errors.append(f"Failed to write log to stream: {str(e)}")
                logger.error("Failed to write log to stream", error=str(e), log_id=str(log.id))
                continue
        
        # Calculate duration
        duration_ms = int((time.time() - start_time) * 1000)
        
        # Update metrics
        INGEST_REQUESTS.labels(tenant_id=tenant_id, status="success").inc()
        INGEST_DURATION.labels(tenant_id=tenant_id).observe(time.time() - start_time)
        
        # Log success
        logger.info(
            "Logs ingested successfully",
            tenant_id=tenant_id,
            batch_id=batch_id,
            ingested_count=ingested_count,
            failed_count=failed_count,
            duration_ms=duration_ms
        )
        
        # Create response
        response = IngestResponse(
            batch_id=batch_id,
            ingested_count=ingested_count,
            failed_count=failed_count,
            errors=errors,
            took_ms=duration_ms
        )
        
        # Add rate limit headers
        headers = get_rate_limit_headers(rate_limiter)
        headers.update({
            "X-Batch-ID": batch_id,
            "X-Ingested-Count": str(ingested_count),
            "X-Failed-Count": str(failed_count)
        })
        
        return JSONResponse(
            content=response.dict(),
            headers=headers
        )
        
    except Exception as e:
        # Update metrics
        INGEST_REQUESTS.labels(tenant_id=tenant_id, status="error").inc()
        
        logger.error("Failed to process log batch", error=str(e), tenant_id=tenant_id)
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error during log processing"
        )


@app.post("/v1/tenants")
async def create_tenant(
    tenant_data: dict,
    request: Request
):
    """
    Create a new tenant (admin only).
    
    This endpoint would typically require admin authentication.
    For now, it's open for demo purposes.
    """
    # TODO: Add proper admin authentication
    
    try:
        # Generate API key
        from libs.common.auth import generate_api_key
        api_key = generate_api_key()
        
        # Store tenant in database
        # TODO: Implement proper tenant creation
        
        tenant_info = {
            "id": tenant_data.get("id", "tenant_" + uuid.uuid4().hex[:8]),
            "name": tenant_data.get("name", "New Tenant"),
            "api_key": api_key,
            "rate_limit_per_minute": tenant_data.get("rate_limit_per_minute", 1000),
            "rate_limit_burst": tenant_data.get("rate_limit_burst", 100),
            "retention_days": tenant_data.get("retention_days", 30)
        }
        
        logger.info("Tenant created", tenant_id=tenant_info["id"])
        
        return {
            "message": "Tenant created successfully",
            "tenant": tenant_info
        }
        
    except Exception as e:
        logger.error("Failed to create tenant", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create tenant"
        )


@app.get("/")
async def root():
    """Root endpoint with service information."""
    return {
        "service": "Log Aggregator - Ingest API",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "health": "/healthz",
            "metrics": "/metrics",
            "docs": "/docs",
            "ingest": "/v1/logs",
            "tenants": "/v1/tenants"
        }
    }


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.auto_reload,
        log_level=settings.log_level.lower()
    )
