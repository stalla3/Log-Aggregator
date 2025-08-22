.PHONY: help up down build test fmt lint seed loadgen clean logs status

# Default target
help:
	@echo "Distributed Log Aggregator - Available commands:"
	@echo ""
	@echo "Development:"
	@echo "  make up          - Start all services with docker-compose"
	@echo "  make down        - Stop all services"
	@echo "  make build       - Build all Docker images"
	@echo "  make logs        - Show logs from all services"
	@echo "  make status      - Show status of all services"
	@echo ""
	@echo "Testing & Quality:"
	@echo "  make test        - Run all tests (unit + e2e)"
	@echo "  make test-unit   - Run unit tests only"
	@echo "  make test-e2e    - Run e2e tests only"
	@echo "  make fmt         - Format Python code with black"
	@echo "  make lint        - Lint Python code with ruff"
	@echo "  make type-check  - Run mypy type checking"
	@echo ""
	@echo "Data & Demo:"
	@echo "  make seed        - Create default tenant and API key"
	@echo "  make loadgen     - Start load generator for demo"
	@echo "  make clean       - Clean up containers, volumes, and images"
	@echo ""
	@echo "Deployment:"
	@echo "  make deploy      - Deploy to production (requires env setup)"
	@echo "  make images      - Build and push Docker images"

# Development
up:
	@echo "Starting all services..."
	docker-compose up -d --build
	@echo "Services started! Dashboard: http://localhost:3000"
	@echo "Ingest API: http://localhost:8000"
	@echo "Query API: http://localhost:8001"
	@echo "Grafana: http://localhost:3001"

down:
	@echo "Stopping all services..."
	docker-compose down

build:
	@echo "Building all Docker images..."
	docker-compose build

logs:
	@echo "Showing logs from all services..."
	docker-compose logs -f

status:
	@echo "Service status:"
	docker-compose ps

# Testing
test: test-unit test-e2e
	@echo "All tests completed!"

test-unit:
	@echo "Running unit tests..."
	pytest tests/unit/ -v --cov=services --cov=libs --cov-report=term-missing

test-e2e:
	@echo "Running e2e tests..."
	pytest tests/e2e/ -v

fmt:
	@echo "Formatting Python code..."
	black services/ libs/ tests/
	@echo "Code formatted!"

lint:
	@echo "Linting Python code..."
	ruff check services/ libs/ tests/
	@echo "Linting completed!"

type-check:
	@echo "Running type checks..."
	mypy services/ libs/

# Data management
seed:
	@echo "Creating default tenant and API key..."
	@if [ ! -f .env ]; then \
		echo "Error: .env file not found. Please copy .env.example and configure it first."; \
		exit 1; \
	fi
	@python scripts/seed.py
	@echo "Default tenant created! Check the output above for your API key."

loadgen:
	@echo "Starting load generator..."
	@if [ ! -f .env ]; then \
		echo "Error: .env file not found. Please copy .env.example and configure it first."; \
		exit 1; \
	fi
	@python scripts/loadgen.py

# Cleanup
clean:
	@echo "Cleaning up containers, volumes, and images..."
	docker-compose down -v --remove-orphans
	docker system prune -f
	docker volume prune -f
	@echo "Cleanup completed!"

# Deployment
deploy:
	@echo "Deploying to production..."
	@echo "This requires proper environment setup and credentials."
	@echo "Please ensure you have:"
	@echo "1. Configured .env.prod with production values"
	@echo "2. Docker registry access"
	@echo "3. Target environment access"
	@echo ""
	@read -p "Continue with deployment? [y/N] " -n 1 -r; \
	if [[ $$REPLY =~ ^[Yy]$$ ]]; then \
		echo "Deploying..."; \
		docker-compose -f docker-compose.prod.yml up -d; \
	else \
		echo "Deployment cancelled."; \
	fi

images:
	@echo "Building and pushing Docker images..."
	@echo "This requires Docker registry access."
	@echo "Images will be tagged and pushed to the configured registry."
	@echo ""
	@read -p "Continue with image build/push? [y/N] " -n 1 -r; \
	if [[ $$REPLY =~ ^[Yy]$$ ]]; then \
		echo "Building and pushing images..."; \
		./scripts/build-images.sh; \
	else \
		echo "Image build/push cancelled."; \
	fi

# Health checks
health:
	@echo "Checking service health..."
	@curl -s http://localhost:8000/healthz | jq . || echo "Ingest API: DOWN"
	@curl -s http://localhost:8001/healthz | jq . || echo "Query API: DOWN"
	@curl -s http://localhost:3000/api/health | jq . || echo "Dashboard: DOWN"
	@echo "Health check completed!"

# Database operations
db-migrate:
	@echo "Running database migrations..."
	docker-compose exec ingest-api alembic upgrade head

db-reset:
	@echo "Resetting database (WARNING: This will delete all data!)"
	@read -p "Are you sure? Type 'yes' to confirm: " -n 3 -r; \
	if [[ $$REPLY =~ ^yes$$ ]]; then \
		echo "Resetting database..."; \
		docker-compose exec postgres psql -U postgres -d logs -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"; \
		docker-compose exec ingest-api alembic upgrade head; \
		echo "Database reset completed!"; \
	else \
		echo "Database reset cancelled."; \
	fi

# Development helpers
dev-setup:
	@echo "Setting up development environment..."
	pip install -r requirements.txt
	cd web/dashboard && npm install
	@echo "Development environment setup completed!"

dev-logs:
	@echo "Showing development logs..."
	docker-compose logs -f ingest-api indexer-worker query-api

# Quick actions
restart: down up
	@echo "Services restarted!"

rebuild: down build up
	@echo "Services rebuilt and restarted!"

# Helpers
check-env:
	@if [ ! -f .env ]; then \
		echo "Error: .env file not found!"; \
		echo "Please copy .env.example to .env and configure it."; \
		exit 1; \
	fi
	@echo "Environment configuration found."

check-deps:
	@echo "Checking dependencies..."
	@command -v docker >/dev/null 2>&1 || { echo "Docker is required but not installed. Aborting." >&2; exit 1; }
	@command -v docker-compose >/dev/null 2>&1 || { echo "Docker Compose is required but not installed. Aborting." >&2; exit 1; }
	@echo "Dependencies check passed!"
