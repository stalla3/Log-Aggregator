"""
Indexer Worker service for the Distributed Log Aggregator.

Consumes logs from Redis Streams using consumer groups,
enriches them with additional metadata, and indexes them
into OpenSearch for fast searching.
"""

import asyncio
import json
import time
from datetime import datetime
from typing import List, Dict, Any, Optional

import aioredis
import structlog
from opensearchpy import AsyncOpenSearch
from prometheus_client import Counter, Histogram, Gauge, generate_latest
from starlette_exporter import PrometheusMiddleware

from libs.common.config import get_settings
from libs.common.database import init_database_async, check_database_health
from libs.common.models import LogEnvelope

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

# Global variables
settings = get_settings()
redis_client: aioredis.Redis = None
opensearch_client: AsyncOpenSearch = None

# Prometheus metrics
LOGS_INDEXED = Counter(
    "logs_indexed_total",
    "Total number of logs indexed",
    ["tenant_id", "level", "status"]
)

INDEXING_DURATION = Histogram(
    "indexing_duration_seconds",
    "Time spent indexing logs",
    ["tenant_id"]
)

BATCH_SIZE = Gauge(
    "indexing_batch_size",
    "Current batch size being processed",
    ["tenant_id"]
)

STREAM_LAG = Gauge(
    "stream_lag_seconds",
    "Lag between ingestion and indexing in seconds",
    ["tenant_id"]
)

DLQ_SIZE = Gauge(
    "dlq_size",
    "Number of failed logs in dead letter queue",
    ["tenant_id"]
)


class IndexerWorker:
    """Worker for consuming logs from Redis Streams and indexing them."""
    
    def __init__(self):
        self.consumer_group = settings.consumer_group_name
        self.consumer_name = settings.consumer_name
        self.batch_size = settings.batch_size
        self.flush_interval = settings.flush_interval
        self.running = False
        self.processed_count = 0
        self.error_count = 0
        
    async def start(self):
        """Start the indexer worker."""
        self.running = True
        logger.info("Starting indexer worker", 
                   consumer_group=self.consumer_group,
                   consumer_name=self.consumer_name)
        
        # Create consumer group if it doesn't exist
        await self._ensure_consumer_group()
        
        # Start processing loop
        while self.running:
            try:
                await self._process_batch()
                await asyncio.sleep(self.flush_interval)
            except Exception as e:
                logger.error("Error in processing loop", error=str(e))
                await asyncio.sleep(5)  # Wait before retrying
        
        logger.info("Indexer worker stopped")
    
    async def stop(self):
        """Stop the indexer worker."""
        self.running = False
        logger.info("Stopping indexer worker")
    
    async def _ensure_consumer_group(self):
        """Ensure the consumer group exists."""
        try:
            # Try to create the consumer group
            await redis_client.xgroup_create(
                "logs:default:app",  # Default stream key
                self.consumer_group,
                id="0",
                mkstream=True
            )
            logger.info("Created consumer group", group=self.consumer_group)
        except Exception as e:
            if "BUSYGROUP" in str(e):
                logger.info("Consumer group already exists", group=self.consumer_group)
            else:
                logger.warning("Could not create consumer group", 
                             group=self.consumer_group, error=str(e))
    
    async def _process_batch(self):
        """Process a batch of logs from the stream."""
        start_time = time.time()
        
        try:
            # Get logs from all tenant streams
            streams = await self._get_active_streams()
            
            for stream_key in streams:
                await self._process_stream(stream_key)
            
            # Update metrics
            duration = time.time() - start_time
            INDEXING_DURATION.labels(tenant_id="all").observe(duration)
            
        except Exception as e:
            logger.error("Error processing batch", error=str(e))
            self.error_count += 1
    
    async def _get_active_streams(self) -> List[str]:
        """Get list of active stream keys."""
        try:
            # Scan for active log streams
            cursor = 0
            streams = []
            
            while True:
                cursor, keys = await redis_client.scan(
                    cursor, 
                    match="logs:*:app", 
                    count=100
                )
                
                for key in keys:
                    # Check if stream has data
                    length = await redis_client.xlen(key)
                    if length > 0:
                        streams.append(key)
                
                if cursor == 0:
                    break
            
            return streams
        except Exception as e:
            logger.error("Error getting active streams", error=str(e))
            return []
    
    async def _process_stream(self, stream_key: str):
        """Process logs from a specific stream."""
        try:
            # Extract tenant ID from stream key
            tenant_id = stream_key.split(":")[1]
            
            # Read from stream using consumer group
            messages = await redis_client.xreadgroup(
                self.consumer_group,
                self.consumer_name,
                {stream_key: ">"},
                count=self.batch_size,
                block=1000  # 1 second timeout
            )
            
            if not messages:
                return
            
            logs_to_index = []
            
            for stream, stream_messages in messages:
                for message_id, fields in stream_messages:
                    try:
                        # Parse log data
                        log_data = self._parse_stream_message(fields)
                        if log_data:
                            log_data["stream_id"] = message_id
                            log_data["tenant_id"] = tenant_id
                            logs_to_index.append(log_data)
                        
                        # Acknowledge message
                        await redis_client.xack(stream_key, self.consumer_group, message_id)
                        
                    except Exception as e:
                        logger.error("Error processing message", 
                                   message_id=message_id, error=str(e))
                        
                        # Move to dead letter queue
                        await self._move_to_dlq(stream_key, message_id, fields, str(e))
            
            # Index logs in batch
            if logs_to_index:
                await self._index_logs_batch(logs_to_index, tenant_id)
                
                # Update metrics
                self.processed_count += len(logs_to_index)
                LOGS_INDEXED.labels(tenant_id=tenant_id, level="all", status="success").inc(len(logs_to_index))
                
        except Exception as e:
            logger.error("Error processing stream", stream_key=stream_key, error=str(e))
    
    def _parse_stream_message(self, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Parse a Redis stream message into log data."""
        try:
            # Convert fields back to proper types
            log_data = {}
            
            # Required fields
            for field in ["id", "tenant_id", "timestamp_utc", "source_service", "level", "message"]:
                if field in fields:
                    log_data[field] = fields[field]
                else:
                    logger.warning("Missing required field", field=field)
                    return None
            
            # Optional fields
            if "fields" in fields and fields["fields"]:
                try:
                    # Parse fields string back to dict
                    fields_str = fields["fields"]
                    if fields_str.startswith("{") and fields_str.endswith("}"):
                        log_data["fields"] = json.loads(fields_str)
                    else:
                        log_data["fields"] = {}
                except json.JSONDecodeError:
                    log_data["fields"] = {}
            
            # Additional fields
            for field in ["trace_id", "span_id", "user_id", "session_id", "ingested_at"]:
                if field in fields:
                    log_data[field] = fields[field]
            
            return log_data
            
        except Exception as e:
            logger.error("Error parsing stream message", error=str(e))
            return None
    
    async def _index_logs_batch(self, logs: List[Dict[str, Any]], tenant_id: str):
        """Index a batch of logs into OpenSearch."""
        if not logs:
            return
        
        start_time = time.time()
        
        try:
            # Group logs by index (month)
            logs_by_index = {}
            for log in logs:
                timestamp = datetime.fromisoformat(log["timestamp_utc"])
                index_name = f"logs-{timestamp.strftime('%Y-%m')}"
                
                if index_name not in logs_by_index:
                    logs_by_index[index_name] = []
                logs_by_index[index_name].append(log)
            
            # Index each group
            for index_name, index_logs in logs_by_index.items():
                await self._index_to_opensearch(index_name, index_logs, tenant_id)
            
            # Update metrics
            duration = time.time() - start_time
            INDEXING_DURATION.labels(tenant_id=tenant_id).observe(duration)
            BATCH_SIZE.labels(tenant_id=tenant_id).set(len(logs))
            
            logger.info("Indexed logs batch", 
                       tenant_id=tenant_id,
                       count=len(logs),
                       duration_ms=int(duration * 1000))
            
        except Exception as e:
            logger.error("Error indexing logs batch", 
                        tenant_id=tenant_id, error=str(e))
            LOGS_INDEXED.labels(tenant_id=tenant_id, level="all", status="error").inc(len(logs))
    
    async def _index_to_opensearch(self, index_name: str, logs: List[Dict[str, Any]], tenant_id: str):
        """Index logs to a specific OpenSearch index."""
        try:
            # Ensure index exists with proper mapping
            await self._ensure_index_mapping(index_name)
            
            # Prepare bulk operations
            bulk_data = []
            for log in logs:
                # Index action
                bulk_data.append({"index": {"_index": index_name, "_id": log["id"]}})
                
                # Document data
                doc = {
                    "tenant_id": log["tenant_id"],
                    "timestamp_utc": log["timestamp_utc"],
                    "source_service": log["source_service"],
                    "level": log["level"],
                    "message": log["message"],
                    "fields": log.get("fields", {}),
                    "trace_id": log.get("trace_id"),
                    "span_id": log.get("span_id"),
                    "user_id": log.get("user_id"),
                    "session_id": log.get("session_id"),
                    "ingested_at": log.get("ingested_at"),
                    "indexed_at": datetime.utcnow().isoformat()
                }
                
                # Add fields as top-level for better search
                if "fields" in doc and isinstance(doc["fields"], dict):
                    for key, value in doc["fields"].items():
                        if key not in doc:  # Don't override existing fields
                            doc[f"fields.{key}"] = value
                
                bulk_data.append(doc)
            
            # Execute bulk operation
            if bulk_data:
                response = await opensearch_client.bulk(
                    body=bulk_data,
                    refresh=True,
                    timeout=f"{settings.index_timeout}s"
                )
                
                # Check for errors
                if response.get("errors"):
                    errors = [item for item in response["items"] if item.get("index", {}).get("error")]
                    logger.error("Bulk indexing errors", 
                               index_name=index_name,
                               error_count=len(errors))
                
        except Exception as e:
            logger.error("Error indexing to OpenSearch", 
                        index_name=index_name, error=str(e))
            raise
    
    async def _ensure_index_mapping(self, index_name: str):
        """Ensure OpenSearch index exists with proper mapping."""
        try:
            # Check if index exists
            exists = await opensearch_client.indices.exists(index=index_name)
            
            if not exists:
                # Create index with mapping
                mapping = {
                    "mappings": {
                        "properties": {
                            "tenant_id": {"type": "keyword"},
                            "timestamp_utc": {"type": "date"},
                            "source_service": {"type": "keyword"},
                            "level": {"type": "keyword"},
                            "message": {"type": "text"},
                            "fields": {"type": "object", "dynamic": True},
                            "trace_id": {"type": "keyword"},
                            "span_id": {"type": "keyword"},
                            "user_id": {"type": "keyword"},
                            "session_id": {"type": "keyword"},
                            "ingested_at": {"type": "date"},
                            "indexed_at": {"type": "date"}
                        }
                    },
                    "settings": {
                        "number_of_shards": settings.index_shards,
                        "number_of_replicas": settings.index_replicas,
                        "refresh_interval": "1s"
                    }
                }
                
                await opensearch_client.indices.create(
                    index=index_name,
                    body=mapping
                )
                
                logger.info("Created OpenSearch index", index_name=index_name)
                
        except Exception as e:
            logger.error("Error ensuring index mapping", 
                        index_name=index_name, error=str(e))
    
    async def _move_to_dlq(self, stream_key: str, message_id: str, fields: Dict[str, Any], error: str):
        """Move failed message to dead letter queue."""
        try:
            dlq_key = f"logs:dlq:{stream_key.split(':')[1]}"
            
            dlq_data = {
                "original_stream": stream_key,
                "original_message_id": message_id,
                "error": error,
                "timestamp": datetime.utcnow().isoformat(),
                **fields
            }
            
            await redis_client.xadd(dlq_key, dlq_data)
            
            # Update DLQ metrics
            dlq_size = await redis_client.xlen(dlq_key)
            DLQ_SIZE.labels(tenant_id=stream_key.split(':')[1]).set(dlq_size)
            
            logger.warning("Moved message to DLQ", 
                          message_id=message_id,
                          stream_key=stream_key,
                          error=error)
            
        except Exception as e:
            logger.error("Error moving message to DLQ", 
                        message_id=message_id, error=str(e))


# Global indexer worker instance
indexer_worker = IndexerWorker()


async def start_indexer():
    """Start the indexer worker."""
    await indexer_worker.start()


async def stop_indexer():
    """Stop the indexer worker."""
    await indexer_worker.stop()


async def main():
    """Main function to run the indexer worker."""
    global redis_client, opensearch_client
    
    logger.info("Starting Indexer Worker service")
    
    try:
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
        await redis_client.ping()
        logger.info("Redis connection established")
        
        # Initialize OpenSearch connection
        opensearch_client = AsyncOpenSearch(
            hosts=[settings.opensearch_url],
            http_compress=True,
            use_ssl=False,  # Set to True in production with proper certs
            verify_certs=False,  # Set to True in production
            ssl_show_warn=False,
            timeout=settings.index_timeout,
            max_retries=3,
            retry_on_timeout=True
        )
        
        # Test OpenSearch connection
        info = await opensearch_client.info()
        logger.info("OpenSearch connection established", 
                   version=info["version"]["number"])
        
        # Start the indexer worker
        await start_indexer()
        
    except KeyboardInterrupt:
        logger.info("Received shutdown signal")
    except Exception as e:
        logger.error("Fatal error in indexer worker", error=str(e))
        raise
    finally:
        # Cleanup
        await stop_indexer()
        
        if redis_client:
            await redis_client.close()
        
        if opensearch_client:
            await opensearch_client.close()
        
        logger.info("Indexer Worker service shutdown complete")


if __name__ == "__main__":
    asyncio.run(main())
