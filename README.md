# Distributed Log Aggregator

A production-grade distributed log aggregation system with real-time ingest → stream → index → search capabilities.

## Architecture

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│   Services  │    │   Ingest    │    │   Indexer   │    │   Query     │
│   (HTTP)    │───▶│    API      │───▶│   Worker    │───▶│    API      │
└─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘
                           │                   │                   │
                           ▼                   ▼                   ▼
                    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
                    │   Redis     │    │ OpenSearch  │    │ PostgreSQL  │
                    │   Streams   │    │   Index     │    │  Metadata   │
                    └─────────────┘    └─────────────┘    └─────────────┘
                           │                   │                   │
                           ▼                   ▼                   ▼
                    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
                    │   Alerts    │    │   Dashboard │    │  Monitoring │
                    │   Worker    │    │   (Next.js) │    │ (Prometheus)│
                    └─────────────┘    └─────────────┘    └─────────────┘
```

## Features

- **Real-time ingestion**: Accept logs from multiple services via HTTP API
- **Reliable streaming**: Redis Streams with consumer groups for fault tolerance
- **Fast search**: OpenSearch indexing with Lucene query support
- **Multi-tenancy**: JWT/API key authentication with rate limiting
- **Live tailing**: Server-Sent Events for real-time log viewing
- **Observability**: Prometheus metrics + Grafana dashboards
- **Production ready**: Docker, CI/CD, monitoring, and scaling configurations

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.11+
- Node.js 18+ (for dashboard)

### One-command local run

```bash
# Clone and start everything
git clone <your-repo>
cd log-aggregator
docker-compose up --build

# In another terminal, seed the system
make seed

# Start load generator
make loadgen

# Access services
# Dashboard: http://localhost:3000
# Ingest API: http://localhost:8000
# Query API: http://localhost:8001
# Grafana: http://localhost:3001
```

### Manual setup

```bash
# Install dependencies
pip install -r requirements.txt
cd web/dashboard && npm install

# Set environment
cp .env.example .env
# Edit .env with your configuration

# Start services
make up
```

## API Examples

### Ingest logs

```bash
# Get API key from seed output
export API_KEY="your-api-key-here"

# Send logs
curl -X POST http://localhost:8000/v1/logs \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '[
    {
      "source_service": "web-api",
      "level": "INFO",
      "message": "User login successful",
      "fields": {"user_id": "123", "ip": "192.168.1.1"}
    }
  ]'
```

### Search logs

```bash
# Search for errors
curl "http://localhost:8001/v1/search?q=level:ERROR&size=10"

# Search with time range
curl "http://localhost:8001/v1/search?q=source_service:web-api&from=2024-01-01T00:00:00Z&to=2024-01-02T00:00:00Z"

# Complex query
curl "http://localhost:8001/v1/search?q=level:ERROR AND source_service:web-api AND fields.user_id:123"
```

### Live tail

```bash
# Stream logs in real-time
curl -N "http://localhost:8001/v1/streams/tail?tenant_id=default"
```

## Configuration

### Environment Variables

```bash
# Database
POSTGRES_URL=postgresql://user:pass@localhost:5432/logs
REDIS_URL=redis://localhost:6379/0
OPENSEARCH_URL=http://localhost:9200

# Security
JWT_SECRET=your-super-secret-key
RATE_LIMIT_PER_MINUTE=1000

# Service URLs
DASHBOARD_BASE_URL=http://localhost:3000
INGEST_API_URL=http://localhost:8000
QUERY_API_URL=http://localhost:8001
```

### Scaling Configuration

- **Ingest API**: Adjust `MAX_WORKERS` and connection pool sizes
- **Indexer**: Tune `BATCH_SIZE` and `FLUSH_INTERVAL`
- **Redis**: Configure memory limits and persistence
- **OpenSearch**: Adjust shard count and replica settings

## Development

### Make targets

```bash
make up          # Start all services
make down        # Stop all services
make test        # Run tests
make fmt         # Format code
make lint        # Lint code
make seed        # Create default tenant
make loadgen     # Start load generator
make clean       # Clean up containers and volumes
```

### Testing

```bash
# Unit tests
pytest tests/unit/

# E2E tests
pytest tests/e2e/

# Coverage
pytest --cov=services --cov=libs tests/
```

### Adding a new service

1. Create service directory in `services/`
2. Add Dockerfile in `deploy/docker/`
3. Update `docker-compose.yml`
4. Add service to CI/CD pipeline

## Deployment

### Docker Registry

```bash
# Build and push
docker build -t ghcr.io/your-org/log-aggregator:latest .
docker push ghcr.io/your-org/log-aggregator:latest
```

### Kubernetes

```bash
# Deploy to cluster
kubectl apply -f ops/k8s/
```

### Cloud (ECS Fargate)

```bash
# Deploy infrastructure
cd ops/terraform
terraform init
terraform apply
```

## Monitoring

### Metrics

- **Ingest**: Rate (logs/sec), latency, error rate
- **Indexing**: Flush latency, batch size, DLQ size
- **Search**: Query latency, cache hit rate
- **Infrastructure**: CPU, memory, disk usage

### Alerts

- High error rates (>5%)
- Indexing lag (>30 seconds)
- Service health checks failing
- Resource utilization >80%

## Troubleshooting

### Common Issues

1. **OpenSearch not starting**: Check memory limits in docker-compose
2. **Redis connection errors**: Verify Redis is running and accessible
3. **High latency**: Adjust batch sizes and worker counts
4. **Memory issues**: Monitor container resource usage

### Logs

```bash
# View service logs
docker-compose logs -f ingest-api
docker-compose logs -f indexer-worker
docker-compose logs -f query-api

# Check OpenSearch logs
docker-compose logs -f opensearch
```

## Next Steps

This is a production-ready foundation for a distributed log aggregation system. Here are the next steps to get it running:

### 🚀 Quick Start

1. **Environment Setup**: Copy `.env.example` to `.env` and configure your settings
2. **Start Services**: Run `make up` to start all services
3. **Initialize System**: Run `make seed` to create sample data
4. **Test the System**: Run `make loadgen` to generate sample logs
5. **Access the Dashboard**: Open http://localhost:3000 in your browser

### 🔧 Development Workflow

1. **Code Quality**: Run `make lint` and `make fmt` before committing
2. **Tests**: Run `make test` to execute the test suite
3. **Coverage**: Ensure test coverage stays above 80%
4. **Documentation**: Update README files when adding new features

### 🚀 Production Deployment

1. **Environment Variables**: Configure production values in `.env`
2. **Secrets Management**: Use proper secret management for production keys
3. **Monitoring**: Set up Prometheus and Grafana for production monitoring
4. **Scaling**: Consider horizontal scaling for high-throughput scenarios
5. **Backup**: Implement backup strategies for PostgreSQL and OpenSearch

### 🔒 Security Considerations

1. **API Keys**: Rotate API keys regularly and use strong secrets
2. **Network Security**: Implement proper network segmentation
3. **Authentication**: Consider integrating with your existing auth system
4. **Audit Logging**: Enable comprehensive audit logging
5. **Vulnerability Scanning**: Regularly scan for security vulnerabilities

### 📊 Monitoring & Observability

1. **Metrics**: Customize Prometheus metrics for your use case
2. **Dashboards**: Create custom Grafana dashboards
3. **Alerting**: Configure alerts for critical system issues
4. **Log Aggregation**: Consider forwarding system logs to this aggregator
5. **Tracing**: Implement distributed tracing for better observability

### 🔄 CI/CD Pipeline

1. **GitHub Actions**: The CI/CD pipeline is already configured
2. **Container Registry**: Images are automatically built and pushed
3. **Testing**: Automated testing runs on every PR
4. **Security**: Vulnerability scanning is integrated
5. **Deployment**: Configure deployment targets for your environments

### 🌐 Cloud Deployment (Optional)

1. **AWS ECS**: Use the provided Terraform configuration
2. **Kubernetes**: Deploy using the Helm charts
3. **Auto-scaling**: Configure auto-scaling based on metrics
4. **Load Balancing**: Set up proper load balancing
5. **Monitoring**: Integrate with cloud monitoring services

### 📈 Performance Tuning

1. **Batch Sizes**: Adjust batch sizes based on your throughput
2. **Connection Pools**: Optimize database and Redis connection pools
3. **Indexing**: Tune OpenSearch indices for your query patterns
4. **Caching**: Implement additional caching layers if needed
5. **Partitioning**: Consider log partitioning strategies for large volumes

### 🔍 Advanced Features

1. **Custom Parsers**: Implement custom log parsing for your formats
2. **Data Enrichment**: Add external data sources for log enrichment
3. **Retention Policies**: Implement sophisticated retention strategies
4. **Compliance**: Add features for regulatory compliance
5. **Multi-tenancy**: Enhance multi-tenant features

## Contributing

Contributions are welcome! Please read our contributing guidelines and submit pull requests.

### Development Guidelines

1. **Code Style**: Follow the established code style (Black, Ruff, MyPy)
2. **Testing**: Write tests for new features and maintain coverage
3. **Documentation**: Update documentation for any API changes
4. **Type Hints**: Use proper type hints throughout the codebase
5. **Error Handling**: Implement proper error handling and logging

## License

This project is licensed under the MIT License - see the LICENSE file for details.
