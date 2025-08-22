#!/usr/bin/env python3
"""
Seed Script for Distributed Log Aggregator

This script initializes the system with sample data, creates the default tenant,
and sets up initial configuration for testing and demonstration.
"""

import asyncio
import json
import sys
from typing import Dict, Any
import aiohttp
import click
from datetime import datetime, timedelta


class SystemSeeder:
    """Seeds the log aggregator system with initial data."""

    def __init__(self, ingest_url: str, query_url: str, api_key: str):
        self.ingest_url = ingest_url
        self.query_url = query_url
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

    async def check_service_health(self, service_name: str, url: str) -> bool:
        """Check if a service is healthy."""
        try:
            async with self.session.get(f"{url}/healthz") as response:
                if response.status == 200:
                    data = await response.json()
                    print(f"✓ {service_name}: {data.get('status', 'unknown')}")
                    return True
                else:
                    print(f"✗ {service_name}: HTTP {response.status}")
                    return False
        except Exception as e:
            print(f"✗ {service_name}: {e}")
            return False

    async def create_tenant(self, tenant_data: Dict[str, Any]) -> bool:
        """Create a new tenant."""
        try:
            async with self.session.post(
                f"{self.ingest_url}/v1/tenants",
                json=tenant_data
            ) as response:
                if response.status == 200:
                    result = await response.json()
                    print(f"✓ Tenant created: {result['tenant']['id']}")
                    return True
                else:
                    print(f"✗ Failed to create tenant: HTTP {response.status}")
                    return False
        except Exception as e:
            print(f"✗ Failed to create tenant: {e}")
            return False

    async def send_sample_logs(self, count: int = 100) -> bool:
        """Send sample logs to demonstrate the system."""
        print(f"\n📝 Sending {count} sample logs...")
        
        # Generate sample logs
        logs = []
        services = ["web-api", "auth-service", "payment-gateway", "user-service", "notification-service"]
        levels = ["INFO", "WARN", "ERROR", "DEBUG"]
        
        base_time = datetime.utcnow() - timedelta(hours=1)
        
        for i in range(count):
            timestamp = base_time + timedelta(seconds=i * 36)  # Spread over the last hour
            service = services[i % len(services)]
            level = levels[i % len(levels)]
            
            # Generate realistic log messages
            if service == "web-api":
                if level == "ERROR":
                    message = "Database connection timeout after 30 seconds"
                elif level == "WARN":
                    message = "Slow database query detected (>2s)"
                else:
                    message = "Request processed successfully"
            elif service == "auth-service":
                if level == "ERROR":
                    message = "Failed to validate JWT token"
                elif level == "WARN":
                    message = "Multiple failed login attempts detected"
                else:
                    message = "User login successful"
            elif service == "payment-gateway":
                if level == "ERROR":
                    message = "Payment processing failed: insufficient funds"
                elif level == "WARN":
                    message = "Payment declined: suspicious activity"
                else:
                    message = "Payment processed successfully"
            else:
                message = f"{service} operation completed"

            log_entry = {
                "tenant_id": "default",
                "timestamp_utc": timestamp.isoformat(),
                "source_service": service,
                "level": level,
                "message": message,
                "fields": {
                    "user_id": f"user_{i % 1000}",
                    "request_id": f"req_{i:06d}",
                    "response_time_ms": 50 + (i % 200)
                },
                "trace_id": f"trace_{i:06d}",
                "span_id": f"span_{i:06d}"
            }
            logs.append(log_entry)

        # Send logs in batches
        batch_size = 50
        success_count = 0
        
        for i in range(0, len(logs), batch_size):
            batch = logs[i:i + batch_size]
            try:
                async with self.session.post(
                    f"{self.ingest_url}/v1/logs",
                    json=batch
                ) as response:
                    if response.status == 200:
                        result = await response.json()
                        success_count += result['ingested_count']
                        print(f"  ✓ Batch {i//batch_size + 1}: {result['ingested_count']} logs ingested")
                    else:
                        print(f"  ✗ Batch {i//batch_size + 1}: HTTP {response.status}")
            except Exception as e:
                print(f"  ✗ Batch {i//batch_size + 1}: {e}")

        print(f"✓ Total logs sent: {success_count}/{count}")
        return success_count > 0

    async def create_saved_queries(self) -> bool:
        """Create sample saved queries."""
        print(f"\n🔍 Creating sample saved queries...")
        
        queries = [
            {
                "name": "High Error Rate",
                "description": "Alert when error rate exceeds threshold",
                "query_string": "level:ERROR",
                "schedule": "*/5 * * * *",
                "threshold": 10,
                "notification_webhook": "https://hooks.slack.com/sample",
                "is_active": True
            },
            {
                "name": "Database Issues",
                "description": "Monitor database connection failures",
                "query_string": 'message:"connection timeout" OR message:"connection refused"',
                "schedule": "*/10 * * * *",
                "threshold": 5,
                "notification_webhook": "https://hooks.slack.com/sample",
                "is_active": True
            },
            {
                "name": "Authentication Failures",
                "description": "Track failed login attempts",
                "query_string": 'message:"authentication failed" OR message:"login failed"',
                "schedule": "*/15 * * * *",
                "threshold": 20,
                "notification_email": "security@company.com",
                "is_active": False
            },
            {
                "name": "Slow Responses",
                "description": "Monitor slow API responses",
                "query_string": 'fields.response_time_ms:>1000',
                "schedule": "*/5 * * * *",
                "threshold": 15,
                "notification_webhook": "https://hooks.slack.com/sample",
                "is_active": True
            }
        ]

        success_count = 0
        for query in queries:
            try:
                async with self.session.post(
                    f"{self.query_url}/v1/saved-queries",
                    json=query
                ) as response:
                    if response.status == 200:
                        print(f"  ✓ Query created: {query['name']}")
                        success_count += 1
                    else:
                        print(f"  ✗ Failed to create query '{query['name']}': HTTP {response.status}")
            except Exception as e:
                print(f"  ✗ Failed to create query '{query['name']}': {e}")

        print(f"✓ Total queries created: {success_count}/{len(queries)}")
        return success_count > 0

    async def run_seed(self):
        """Run the complete seeding process."""
        print("🌱 Seeding Distributed Log Aggregator System")
        print("=" * 50)

        # Check service health
        print("\n🏥 Checking service health...")
        ingest_healthy = await self.check_service_health("Ingest API", self.ingest_url)
        query_healthy = await self.check_service_health("Query API", self.query_url)

        if not (ingest_healthy and query_healthy):
            print("❌ Some services are not healthy. Please check the system and try again.")
            return False

        # Create default tenant (if not exists)
        print(f"\n👥 Setting up tenant...")
        tenant_data = {
            "id": "default",
            "name": "Default Tenant",
            "rate_limit_per_minute": 1000,
            "rate_limit_burst": 100,
            "retention_days": 30
        }
        
        await self.create_tenant(tenant_data)

        # Send sample logs
        await self.send_sample_logs(200)

        # Create saved queries
        await self.create_saved_queries()

        print(f"\n🎉 Seeding completed successfully!")
        print(f"\n📋 Next steps:")
        print(f"   1. Check the dashboard at http://localhost:3000")
        print(f"   2. Run load tests: python scripts/loadgen.py")
        print(f"   3. Explore the APIs at:")
        print(f"      - Ingest API: {self.ingest_url}/docs")
        print(f"      - Query API: {self.query_url}/docs")
        print(f"   4. Monitor metrics at http://localhost:9090 (Prometheus)")
        print(f"   5. View logs at http://localhost:5601 (OpenSearch Dashboards)")

        return True


@click.command()
@click.option('--ingest-url', default='http://localhost:8000', help='Ingest API URL')
@click.option('--query-url', default='http://localhost:8001', help='Query API URL')
@click.option('--api-key', default='sk-1234567890abcdef', help='API key for authentication')
def main(ingest_url: str, query_url: str, api_key: str):
    """Seed the log aggregator system with initial data."""
    async def run():
        async with SystemSeeder(ingest_url, query_url, api_key) as seeder:
            await seeder.run_seed()
    
    asyncio.run(run())


if __name__ == "__main__":
    main()
