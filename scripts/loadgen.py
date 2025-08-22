#!/usr/bin/env python3
"""
Load Generator for Distributed Log Aggregator

This script generates sample log data to demonstrate the system's capabilities.
It simulates various types of logs from different services and sends them to the Ingest API.
"""

import asyncio
import json
import random
import time
from datetime import datetime, timedelta
from typing import List, Dict, Any
import aiohttp
import click


class LogGenerator:
    """Generates realistic log data for testing the log aggregator."""

    def __init__(self, ingest_url: str, api_key: str):
        self.ingest_url = ingest_url
        self.api_key = api_key
        self.session = None

    async def __aenter__(self):
        self.session = aiohttp.ClientSession(
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()

    def generate_log_entry(self, service: str, timestamp: datetime) -> Dict[str, Any]:
        """Generate a single log entry."""
        log_levels = ["INFO", "WARN", "ERROR", "DEBUG"]
        weights = [0.6, 0.2, 0.15, 0.05]  # INFO most common, DEBUG least common
        
        level = random.choices(log_levels, weights=weights)[0]
        
        # Generate different types of logs based on service and level
        if service == "web-api":
            if level == "ERROR":
                messages = [
                    "Database connection timeout after 30 seconds",
                    "Failed to process request: invalid JSON payload",
                    "Authentication token expired",
                    "Rate limit exceeded for user",
                    "Internal server error: null pointer exception"
                ]
            elif level == "WARN":
                messages = [
                    "Slow database query detected (>2s)",
                    "High memory usage: 85% of available memory",
                    "Deprecated API endpoint called",
                    "User session expired"
                ]
            else:
                messages = [
                    "Request processed successfully",
                    "User authenticated successfully",
                    "Database query executed in 45ms",
                    "Cache hit for user profile"
                ]
        elif service == "auth-service":
            if level == "ERROR":
                messages = [
                    "Failed to validate JWT token",
                    "Database connection failed",
                    "Password hash verification failed",
                    "Rate limit exceeded for IP"
                ]
            elif level == "WARN":
                messages = [
                    "Multiple failed login attempts detected",
                    "Suspicious login pattern detected",
                    "Password reset requested"
                ]
            else:
                messages = [
                    "User login successful",
                    "Token refreshed successfully",
                    "Password changed successfully"
                ]
        elif service == "payment-gateway":
            if level == "ERROR":
                messages = [
                    "Payment processing failed: insufficient funds",
                    "Credit card validation failed",
                    "Transaction timeout",
                    "Gateway connection error"
                ]
            elif level == "WARN":
                messages = [
                    "Payment declined: suspicious activity",
                    "Retry attempt for failed payment",
                    "High transaction volume detected"
                ]
            else:
                messages = [
                    "Payment processed successfully",
                    "Refund processed successfully",
                    "Subscription renewed"
                ]
        else:
            messages = [
                "Service operation completed",
                "Health check passed",
                "Configuration updated"
            ]

        message = random.choice(messages)
        
        # Generate structured fields based on the message
        fields = {}
        if "user" in message.lower():
            fields["user_id"] = f"user_{random.randint(1000, 9999)}"
        if "payment" in message.lower():
            fields["amount"] = round(random.uniform(10.0, 1000.0), 2)
            fields["currency"] = "USD"
        if "database" in message.lower():
            fields["query_time_ms"] = random.randint(50, 5000)
        if "rate limit" in message.lower():
            fields["ip_address"] = f"192.168.{random.randint(1, 255)}.{random.randint(1, 255)}"
            fields["user_agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

        # Generate trace and span IDs for distributed tracing
        trace_id = f"trace_{random.randint(100000, 999999)}"
        span_id = f"span_{random.randint(100000, 999999)}"

        return {
            "tenant_id": "default",
            "timestamp_utc": timestamp.isoformat(),
            "source_service": service,
            "level": level,
            "message": message,
            "fields": fields,
            "trace_id": trace_id,
            "span_id": span_id,
            "user_id": fields.get("user_id"),
            "session_id": f"session_{random.randint(100000, 999999)}"
        }

    def generate_batch(self, services: List[str], batch_size: int, base_time: datetime) -> List[Dict[str, Any]]:
        """Generate a batch of log entries."""
        logs = []
        for _ in range(batch_size):
            service = random.choice(services)
            # Add some time variation within the batch
            timestamp = base_time + timedelta(seconds=random.randint(0, 60))
            logs.append(self.generate_log_entry(service, timestamp))
        return logs

    async def send_batch(self, logs: List[Dict[str, Any]]) -> bool:
        """Send a batch of logs to the Ingest API."""
        try:
            async with self.session.post(
                f"{self.ingest_url}/v1/logs",
                json=logs
            ) as response:
                if response.status == 200:
                    result = await response.json()
                    print(f"✓ Batch sent: {result['ingested_count']} logs ingested, {result['took_ms']}ms")
                    return True
                else:
                    print(f"✗ Batch failed: HTTP {response.status}")
                    return False
        except Exception as e:
            print(f"✗ Batch failed: {e}")
            return False

    async def run_load_test(
        self,
        duration_minutes: int,
        batch_size: int,
        batches_per_minute: int,
        services: List[str]
    ):
        """Run the load test for the specified duration."""
        print(f"🚀 Starting load test:")
        print(f"   Duration: {duration_minutes} minutes")
        print(f"   Batch size: {batch_size} logs")
        print(f"   Batches per minute: {batches_per_minute}")
        print(f"   Services: {', '.join(services)}")
        print(f"   Total logs: {duration_minutes * batches_per_minute * batch_size:,}")
        print()

        start_time = datetime.utcnow()
        end_time = start_time + timedelta(minutes=duration_minutes)
        batch_interval = 60.0 / batches_per_minute  # seconds between batches
        
        total_batches = 0
        successful_batches = 0
        total_logs = 0

        try:
            while datetime.utcnow() < end_time:
                batch_start = time.time()
                
                # Generate and send batch
                base_time = datetime.utcnow()
                logs = self.generate_batch(services, batch_size, base_time)
                
                success = await self.send_batch(logs)
                total_batches += 1
                if success:
                    successful_batches += 1
                    total_logs += len(logs)

                # Calculate delay to maintain rate
                elapsed = time.time() - batch_start
                delay = max(0, batch_interval - elapsed)
                if delay > 0:
                    await asyncio.sleep(delay)

        except KeyboardInterrupt:
            print("\n⏹️  Load test interrupted by user")
        
        # Print summary
        duration = (datetime.utcnow() - start_time).total_seconds()
        print(f"\n📊 Load test completed:")
        print(f"   Duration: {duration:.1f} seconds")
        print(f"   Batches sent: {total_batches}")
        print(f"   Successful batches: {successful_batches}")
        print(f"   Failed batches: {total_batches - successful_batches}")
        print(f"   Total logs: {total_logs:,}")
        print(f"   Success rate: {(successful_batches/total_batches)*100:.1f}%")
        print(f"   Logs per second: {total_logs/duration:.1f}")


@click.command()
@click.option('--ingest-url', default='http://localhost:8000', help='Ingest API URL')
@click.option('--api-key', default='sk-1234567890abcdef', help='API key for authentication')
@click.option('--duration', default=5, help='Test duration in minutes')
@click.option('--batch-size', default=100, help='Number of logs per batch')
@click.option('--rate', default=10, help='Batches per minute')
@click.option('--services', default='web-api,auth-service,payment-gateway', help='Comma-separated list of services')
def main(ingest_url: str, api_key: str, duration: int, batch_size: int, rate: int, services: str):
    """Run a load test against the Log Aggregator Ingest API."""
    service_list = [s.strip() for s in services.split(',')]
    
    async def run():
        async with LogGenerator(ingest_url, api_key) as generator:
            await generator.run_load_test(duration, batch_size, rate, service_list)
    
    asyncio.run(run())


if __name__ == "__main__":
    main()
