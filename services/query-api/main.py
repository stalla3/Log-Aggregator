"""
Query API service for the Distributed Log Aggregator.

Provides search functionality, streaming log tail, and saved queries
management. Queries OpenSearch for fast log retrieval.
"""

import asyncio
import json
import time
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any

import aioredis
import structlog
from fastapi import FastAPI, HTTPException, Depends, Request, Response, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from opensearchpy import AsyncOpenSearch
from prometheus_client import Counter, Histogram, generate_latest
from starlette_exporter import PrometheusMiddleware

from libs.common.auth import get_current_tenant, get_current_tenant_optional
from libs.common.config import get_settings
from libs.common.database import init_database_async, check_database_health
from libs.common.models import (
    SearchRequest, SearchResponse, LogEnvelope, 
    SavedQuery, StreamTailRequest, HealthResponse
)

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
    title="Log Aggregator - Query API",
    description="API for searching and querying logs from the distributed log aggregation system",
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
SEARCH_REQUESTS = Counter(
    "search_requests_total",
    "Total number of search requests",
    ["tenant_id", "status"]
)

SEARCH_DURATION = Histogram(
    "search_duration_seconds",
    "Time spent processing search requests",
    ["tenant_id"]
)

STREAM_REQUESTS = Counter(
    "stream_requests_total",
    "Total number of stream requests",
    ["tenant_id", "status"]
)

# Global variables
settings = get_settings()
redis_client: aioredis.Redis = None
opensearch_client: AsyncOpenSearch = None


@app.on_event("startup")
async def startup_event():
    """Initialize services on startup."""
    global redis_client, opensearch_client
    
    logger.info("Starting Query API service")
    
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
    
    # Initialize OpenSearch connection
    opensearch_client = AsyncOpenSearch(
        hosts=[settings.opensearch_url],
        http_compress=True,
        use_ssl=False,  # Set to True in production with proper certs
        verify_certs=False,  # Set to True in production
        ssl_show_warn=False,
        timeout=settings.search_timeout,
        max_retries=3,
        retry_on_timeout=True
    )
    
    # Test OpenSearch connection
    try:
        info = await opensearch_client.info()
        logger.info("OpenSearch connection established", 
                   version=info["version"]["number"])
    except Exception as e:
        logger.error("Failed to connect to OpenSearch", error=str(e))
        raise
    
    logger.info("Query API service started successfully")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    global redis_client, opensearch_client
    
    logger.info("Shutting down Query API service")
    
    if redis_client:
        await redis_client.close()
    
    if opensearch_client:
        await opensearch_client.close()
    
    logger.info("Query API service shutdown complete")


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
    
    # Check OpenSearch health
    opensearch_healthy = False
    try:
        await opensearch_client.ping()
        opensearch_healthy = True
    except Exception:
        pass
    
    # Determine overall health
    overall_healthy = redis_healthy and db_healthy and opensearch_healthy
    
    health_status = HealthResponse(
        status="healthy" if overall_healthy else "unhealthy",
        timestamp=datetime.utcnow(),
        version="1.0.0",
        uptime_seconds=time.time() - start_time,
        checks={
            "redis": "healthy" if redis_healthy else "unhealthy",
            "database": "healthy" if db_healthy else "unhealthy",
            "opensearch": "healthy" if opensearch_healthy else "unhealthy"
        }
    )
    
    status_code = 200 if overall_healthy else 503
    return JSONResponse(content=health_status.dict(), status_code=status_code)


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint."""
    return Response(content=generate_latest(), media_type="text/plain")


@app.get("/v1/search")
async def search_logs(
    q: str = Query(..., description="Lucene query string"),
    tenant_id: str = Depends(get_current_tenant),
    from_time: Optional[str] = Query(None, description="Start time (ISO format)"),
    to_time: Optional[str] = Query(None, description="End time (ISO format)"),
    level: Optional[str] = Query(None, description="Filter by log level"),
    source_service: Optional[str] = Query(None, description="Filter by source service"),
    size: int = Query(50, ge=1, le=1000, description="Number of results"),
    page: int = Query(1, ge=1, description="Page number"),
    sort: str = Query("timestamp_utc:desc", description="Sort order")
):
    """
    Search logs using Lucene query syntax.
    
    Supports complex queries with filters, time ranges, and sorting.
    Results are paginated and can be sorted by various fields.
    """
    start_time = time.time()
    
    try:
        # Build search query
        search_body = await _build_search_query(
            q, tenant_id, from_time, to_time, level, source_service, size, page, sort
        )
        
        # Execute search
        response = await opensearch_client.search(
            body=search_body,
            index="logs-*",  # Search across all log indices
            timeout=f"{settings.search_timeout}s"
        )
        
        # Process results
        hits = []
        for hit in response["hits"]["hits"]:
            source = hit["_source"]
            log = LogEnvelope(
                id=hit["_id"],
                tenant_id=source["tenant_id"],
                timestamp_utc=datetime.fromisoformat(source["timestamp_utc"]),
                source_service=source["source_service"],
                level=source["level"],
                message=source["message"],
                fields=source.get("fields", {}),
                trace_id=source.get("trace_id"),
                span_id=source.get("span_id"),
                user_id=source.get("user_id"),
                session_id=source.get("session_id"),
                ingested_at=datetime.fromisoformat(source["ingested_at"]) if source.get("ingested_at") else None,
                index_name=hit["_index"]
            )
            hits.append(log)
        
        # Calculate pagination
        total = response["hits"]["total"]["value"]
        total_pages = (total + size - 1) // size
        
        # Calculate duration
        duration_ms = int((time.time() - start_time) * 1000)
        
        # Update metrics
        SEARCH_REQUESTS.labels(tenant_id=tenant_id, status="success").inc()
        SEARCH_DURATION.labels(tenant_id=tenant_id).observe(time.time() - start_time)
        
        # Create response
        search_response = SearchResponse(
            hits=hits,
            total=total,
            took_ms=duration_ms,
            page=page,
            size=size,
            total_pages=total_pages
        )
        
        logger.info("Search completed successfully", 
                   tenant_id=tenant_id,
                   query=q,
                   total=total,
                   duration_ms=duration_ms)
        
        return search_response
        
    except Exception as e:
        # Update metrics
        SEARCH_REQUESTS.labels(tenant_id=tenant_id, status="error").inc()
        
        logger.error("Search failed", 
                    tenant_id=tenant_id,
                    query=q,
                    error=str(e))
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Search failed"
        )


async def _build_search_query(
    q: str,
    tenant_id: str,
    from_time: Optional[str],
    to_time: Optional[str],
    level: Optional[str],
    source_service: Optional[str],
    size: int,
    page: int,
    sort: str
) -> Dict[str, Any]:
    """Build OpenSearch search query."""
    # Start with base query
    must_clauses = [
        {"term": {"tenant_id": tenant_id}},
        {"query_string": {"query": q}}
    ]
    
    # Add time range filter
    if from_time or to_time:
        time_filter = {}
        if from_time:
            time_filter["gte"] = from_time
        if to_time:
            time_filter["lte"] = to_time
        
        must_clauses.append({
            "range": {"timestamp_utc": time_filter}
        })
    
    # Add level filter
    if level:
        must_clauses.append({"term": {"level": level.upper()}})
    
    # Add source service filter
    if source_service:
        must_clauses.append({"term": {"source_service": source_service}})
    
    # Build query
    query = {
        "bool": {
            "must": must_clauses,
            "filter": []
        }
    }
    
    # Build search body
    search_body = {
        "query": query,
        "sort": [{"timestamp_utc": {"order": "desc"}}],
        "size": size,
        "from": (page - 1) * size,
        "_source": [
            "tenant_id", "timestamp_utc", "source_service", "level",
            "message", "fields", "trace_id", "span_id", "user_id",
            "session_id", "ingested_at"
        ]
    }
    
    # Parse sort parameter
    if sort and ":" in sort:
        field, order = sort.split(":")
        search_body["sort"] = [{field: {"order": order}}]
    
    return search_body


@app.get("/v1/streams/tail")
async def stream_logs_tail(
    tenant_id: str = Depends(get_current_tenant),
    topic: str = Query("app", description="Log topic to tail"),
    since: Optional[str] = Query(None, description="Start tailing from this time (ISO format)"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of logs to return")
):
    """
    Stream logs in real-time using Server-Sent Events.
    
    Provides a live tail of logs as they are ingested.
    Uses Redis pub/sub for real-time updates.
    """
    try:
        # Update metrics
        STREAM_REQUESTS.labels(tenant_id=tenant_id, status="started").inc()
        
        logger.info("Starting log stream", 
                   tenant_id=tenant_id,
                   topic=topic,
                   since=since)
        
        async def event_generator():
            try:
                # Get initial logs
                if since:
                    # Get logs since the specified time
                    stream_key = f"logs:{tenant_id}:{topic}"
                    logs = await redis_client.xrange(
                        stream_key,
                        min=since,
                        count=limit
                    )
                    
                    for log_id, fields in logs:
                        yield f"data: {json.dumps(fields)}\n\n"
                
                # Subscribe to new logs
                pubsub = redis_client.pubsub()
                channel_name = f"logs:{tenant_id}:{topic}:new"
                await pubsub.subscribe(channel_name)
                
                try:
                    while True:
                        message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                        if message and message["type"] == "message":
                            log_data = json.loads(message["data"])
                            yield f"data: {json.dumps(log_data)}\n\n"
                        
                        # Keep connection alive
                        yield ": keepalive\n\n"
                        
                finally:
                    await pubsub.unsubscribe(channel_name)
                    await pubsub.close()
                    
            except Exception as e:
                logger.error("Error in stream generator", 
                           tenant_id=tenant_id,
                           error=str(e))
                yield f"data: {json.dumps({'error': str(e)})}\n\n"
        
        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Headers": "Cache-Control"
            }
        )
        
    except Exception as e:
        # Update metrics
        STREAM_REQUESTS.labels(tenant_id=tenant_id, status="error").inc()
        
        logger.error("Stream request failed", 
                    tenant_id=tenant_id,
                    error=str(e))
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stream request failed"
        )


@app.get("/v1/saved-queries")
async def get_saved_queries(
    tenant_id: str = Depends(get_current_tenant)
):
    """Get saved queries for a tenant."""
    try:
        # TODO: Implement database lookup for saved queries
        # For now, return empty list
        
        return {
            "queries": [],
            "total": 0
        }
        
    except Exception as e:
        logger.error("Failed to get saved queries", 
                    tenant_id=tenant_id,
                    error=str(e))
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get saved queries"
        )


@app.post("/v1/saved-queries")
async def create_saved_query(
    query: SavedQuery,
    tenant_id: str = Depends(get_current_tenant)
):
    """Create a new saved query."""
    try:
        # Ensure tenant ID matches
        query.tenant_id = tenant_id
        
        # TODO: Implement database storage for saved queries
        
        logger.info("Saved query created", 
                   tenant_id=tenant_id,
                   query_name=query.name)
        
        return {
            "message": "Saved query created successfully",
            "query": query
        }
        
    except Exception as e:
        logger.error("Failed to create saved query", 
                    tenant_id=tenant_id,
                    error=str(e))
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create saved query"
        )


@app.get("/v1/export")
async def export_logs(
    q: str = Query(..., description="Lucene query string"),
    tenant_id: str = Depends(get_current_tenant),
    format: str = Query("json", description="Export format (json, ndjson)"),
    from_time: Optional[str] = Query(None, description="Start time (ISO format)"),
    to_time: Optional[str] = Query(None, description="End time (ISO format)")
):
    """
    Export logs in various formats.
    
    Supports JSON and NDJSON formats for bulk export.
    """
    try:
        # Build search query (no pagination for export)
        search_body = await _build_search_query(
            q, tenant_id, from_time, to_time, None, None, 10000, 1, "timestamp_utc:desc"
        )
        
        # Execute search
        response = await opensearch_client.search(
            body=search_body,
            index="logs-*",
            timeout=f"{settings.search_timeout}s",
            scroll="5m"
        )
        
        # Process results
        logs = []
        for hit in response["hits"]["hits"]:
            source = hit["_source"]
            log = {
                "id": hit["_id"],
                "timestamp": source["timestamp_utc"],
                "level": source["level"],
                "source_service": source["source_service"],
                "message": source["message"],
                "fields": source.get("fields", {})
            }
            logs.append(log)
        
        # Format response based on requested format
        if format.lower() == "ndjson":
            content = "\n".join(json.dumps(log) for log in logs)
            media_type = "application/x-ndjson"
            filename = f"logs_{tenant_id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.ndjson"
        else:
            content = json.dumps(logs, indent=2)
            media_type = "application/json"
            filename = f"logs_{tenant_id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
        
        logger.info("Logs exported successfully", 
                   tenant_id=tenant_id,
                   format=format,
                   count=len(logs))
        
        return Response(
            content=content,
            media_type=media_type,
            headers={
                "Content-Disposition": f"attachment; filename={filename}"
            }
        )
        
    except Exception as e:
        logger.error("Export failed", 
                    tenant_id=tenant_id,
                    error=str(e))
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Export failed"
        )


@app.get("/")
async def root():
    """Root endpoint with service information."""
    return {
        "service": "Log Aggregator - Query API",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "health": "/healthz",
            "metrics": "/metrics",
            "docs": "/docs",
            "search": "/v1/search",
            "stream": "/v1/streams/tail",
            "saved_queries": "/v1/saved-queries",
            "export": "/v1/export"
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
