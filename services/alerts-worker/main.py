"""
Alerts Worker service for the Distributed Log Aggregator.

This worker runs saved queries on a schedule and triggers notifications
(e.g., webhooks, emails) if defined thresholds are met.
"""

import asyncio
import json
import time
from datetime import datetime
from typing import List, Dict, Any, Optional

import aioredis
import structlog
from opensearchpy import AsyncOpenSearch
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from prometheus_client import Counter, Histogram, generate_latest
import aiohttp

from libs.common.config import get_settings
from libs.common.database import init_database_async, check_database_health
from libs.common.models import SavedQuery, LogEnvelope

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
scheduler: AsyncIOScheduler = None

# Prometheus metrics
ALERT_CHECKS = Counter(
    "alert_checks_total",
    "Total number of alert checks",
    ["tenant_id", "query_name", "status"]
)

ALERT_NOTIFICATIONS = Counter(
    "alert_notifications_total",
    "Total number of alert notifications sent",
    ["tenant_id", "query_name", "type", "status"]
)

ALERT_DURATION = Histogram(
    "alert_duration_seconds",
    "Time spent processing alerts",
    ["tenant_id", "query_name"]
)


class AlertWorker:
    """Worker for processing scheduled alerts and sending notifications."""

    def __init__(self):
        self.running = False
        self.processed_count = 0
        self.error_count = 0

    async def start(self):
        """Start the alert worker."""
        self.running = True
        logger.info("Starting alert worker")

        # Start scheduler
        global scheduler
        scheduler = AsyncIOScheduler()
        scheduler.start()

        # Schedule initial job to load saved queries
        scheduler.add_job(
            self._load_and_schedule_queries,
            'interval',
            minutes=5,
            id='load_queries'
        )

        # Load queries immediately
        await self._load_and_schedule_queries()

        logger.info("Alert worker started successfully")

    async def stop(self):
        """Stop the alert worker."""
        self.running = False

        if scheduler:
            scheduler.shutdown()

        logger.info("Alert worker stopped")

    async def _load_and_schedule_queries(self):
        """Load saved queries from database and schedule them."""
        try:
            # TODO: Load saved queries from database
            # For now, use a sample query for demonstration
            sample_queries = [
                SavedQuery(
                    id="sample-1",
                    tenant_id="default",
                    name="High Error Rate",
                    description="Alert when error rate is high",
                    query_string="level:ERROR",
                    schedule="*/5 * * * *",  # Every 5 minutes
                    threshold=10,
                    notification_webhook="https://hooks.slack.com/sample",
                    is_active=True
                )
            ]

            # Clear existing jobs
            for job in scheduler.get_jobs():
                if job.id.startswith('query_'):
                    scheduler.remove_job(job.id)

            # Schedule new jobs
            for query in sample_queries:
                if query.is_active and query.schedule:
                    job_id = f"query_{query.id}"
                    scheduler.add_job(
                        self._run_query_alert,
                        'cron',
                        args=[query],
                        id=job_id,
                        **self._parse_cron_schedule(query.schedule)
                    )

                    logger.info("Scheduled alert query",
                               query_id=query.id,
                               query_name=query.name,
                               schedule=query.schedule)

        except Exception as e:
            logger.error("Error loading saved queries", error=str(e))

    def _parse_cron_schedule(self, cron_expr: str) -> Dict[str, Any]:
        """Parse cron expression into APScheduler format."""
        # Simple cron parser - in production, use a more robust library
        parts = cron_expr.split()
        if len(parts) != 5:
            return {}

        minute, hour, day, month, day_of_week = parts

        schedule = {}
        if minute != "*":
            schedule["minute"] = minute
        if hour != "*":
            schedule["hour"] = hour
        if day != "*":
            schedule["day"] = day
        if month != "*":
            schedule["month"] = month
        if day_of_week != "*":
            schedule["day_of_week"] = day_of_week

        return schedule

    async def _run_query_alert(self, query: SavedQuery):
        """Run a scheduled query and check if alerts should be triggered."""
        start_time = time.time()

        try:
            logger.info("Running scheduled query",
                       query_id=query.id,
                       query_name=query.name,
                       tenant_id=query.tenant_id)

            # Execute query
            results = await self._execute_query(query)

            # Check threshold
            if len(results) >= (query.threshold or 0):
                await self._send_alert(query, results)

            # Update metrics
            duration = time.time() - start_time
            ALERT_CHECKS.labels(
                tenant_id=query.tenant_id,
                query_name=query.name,
                status="success"
            ).inc()
            ALERT_DURATION.labels(
                tenant_id=query.tenant_id,
                query_name=query.name
            ).observe(duration)

            # Update last run time
            query.last_run = datetime.utcnow()
            # TODO: Update in database

            logger.info("Query alert completed",
                       query_id=query.id,
                       query_name=query.name,
                       result_count=len(results),
                       duration_ms=int(duration * 1000))

        except Exception as e:
            # Update metrics
            ALERT_CHECKS.labels(
                tenant_id=query.tenant_id,
                query_name=query.name,
                status="error"
            ).inc()

            logger.error("Error running query alert",
                        query_id=query.id,
                        query_name=query.name,
                        error=str(e))

    async def _execute_query(self, query: SavedQuery) -> List[Dict[str, Any]]:
        """Execute a query against OpenSearch."""
        try:
            # Build search query
            search_body = {
                "query": {
                    "bool": {
                        "must": [
                            {"term": {"tenant_id": query.tenant_id}},
                            {"query_string": {"query": query.query_string}}
                        ]
                    }
                },
                "size": 1000,  # Get up to 1000 results for threshold checking
                "sort": [{"timestamp_utc": {"order": "desc"}}],
                "_source": ["timestamp_utc", "level", "source_service", "message"]
            }

            # Add time range (last hour by default)
            search_body["query"]["bool"]["filter"] = [
                {
                    "range": {
                        "timestamp_utc": {
                            "gte": "now-1h"
                        }
                    }
                }
            ]

            # Execute search
            response = await opensearch_client.search(
                body=search_body,
                index="logs-*",
                timeout=f"{settings.search_timeout}s"
            )

            # Process results
            results = []
            for hit in response["hits"]["hits"]:
                source = hit["_source"]
                results.append({
                    "id": hit["_id"],
                    "timestamp": source["timestamp_utc"],
                    "level": source["level"],
                    "source_service": source["source_service"],
                    "message": source["message"]
                })

            return results

        except Exception as e:
            logger.error("Error executing query",
                        query_id=query.id,
                        error=str(e))
            raise

    async def _send_alert(self, query: SavedQuery, results: List[Dict[str, Any]]):
        """Send alert notifications."""
        try:
            # Prepare alert message
            alert_message = {
                "alert_id": f"alert_{int(time.time())}",
                "query_id": query.id,
                "query_name": query.name,
                "tenant_id": query.tenant_id,
                "triggered_at": datetime.utcnow().isoformat(),
                "threshold": query.threshold,
                "actual_count": len(results),
                "results": results[:10]  # Include first 10 results
            }

            # Send webhook notification
            if query.notification_webhook:
                await self._send_webhook(query.notification_webhook, alert_message)

            # Send email notification
            if query.notification_email:
                await self._send_email(query.notification_email, alert_message)

            # Update metrics
            ALERT_NOTIFICATIONS.labels(
                tenant_id=query.tenant_id,
                query_name=query.name,
                type="webhook" if query.notification_webhook else "email",
                status="success"
            ).inc()

            logger.info("Alert notification sent",
                       query_id=query.id,
                       query_name=query.name,
                       notification_type="webhook" if query.notification_webhook else "email")

        except Exception as e:
            # Update metrics
            ALERT_NOTIFICATIONS.labels(
                tenant_id=query.tenant_id,
                query_name=query.name,
                type="webhook" if query.notification_webhook else "email",
                status="error"
            ).inc()

            logger.error("Error sending alert notification",
                        query_id=query.id,
                        error=str(e))

    async def _send_webhook(self, webhook_url: str, alert_message: Dict[str, Any]):
        """Send webhook notification."""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    webhook_url,
                    json=alert_message,
                    timeout=aiohttp.ClientTimeout(total=settings.webhook_timeout)
                ) as response:
                    if response.status >= 400:
                        logger.warning("Webhook request failed",
                                      url=webhook_url,
                                      status=response.status)

        except Exception as e:
            logger.error("Error sending webhook",
                        url=webhook_url,
                        error=str(e))
            raise

    async def _send_email(self, email: str, alert_message: Dict[str, Any]):
        """Send email notification."""
        # TODO: Implement email sending
        # This would use the SMTP configuration from settings
        logger.info("Email notification would be sent",
                   email=email,
                   alert_id=alert_message["alert_id"])


# Global alert worker instance
alert_worker = AlertWorker()


async def start_alert_worker():
    """Start the alert worker."""
    await alert_worker.start()


async def stop_alert_worker():
    """Stop the alert worker."""
    await alert_worker.stop()


async def main():
    """Main function to run the alert worker."""
    global redis_client, opensearch_client

    logger.info("Starting Alerts Worker service")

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
            timeout=settings.search_timeout,
            max_retries=3,
            retry_on_timeout=True
        )

        # Test OpenSearch connection
        info = await opensearch_client.info()
        logger.info("OpenSearch connection established",
                   version=info["version"]["number"])

        # Start the alert worker
        await start_alert_worker()

        # Keep the service running
        while True:
            await asyncio.sleep(1)

    except KeyboardInterrupt:
        logger.info("Received shutdown signal")
    except Exception as e:
        logger.error("Fatal error in alert worker", error=str(e))
        raise
    finally:
        # Cleanup
        await stop_alert_worker()

        if redis_client:
            await redis_client.close()

        if opensearch_client:
            await opensearch_client.close()

        logger.info("Alerts Worker service shutdown complete")


if __name__ == "__main__":
    asyncio.run(main())
