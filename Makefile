# ─────────────────────────────────────────────────────────────────────────────
# FDAM ML Studio — Makefile (Phase 5-B)
# Convenience shortcuts for Docker Compose + local development tasks.
#
# Quick reference:
#   make up            Start services in JSON mode (dev-friendly, direct ports)
#   make up-prod       Start services in PostgreSQL + nginx mode (single port 80)
#   make down          Stop all services
#   make migrate       Run Alembic migrations inside the API container
#   make import-json   Migrate existing JSON metadata into PostgreSQL
#   make logs          Follow all service logs
#   make status        Show container status
#   make restart       Restart all running containers
#   make build         Rebuild Docker images (base mode)
#   make build-prod    Rebuild Docker images for production mode
#   make test          Run pytest + ruff + frontend tsc build (local deps required)
#   make clean         Remove containers + named volumes + prune images
#   make clean-runtime Remove runtime artifacts (outputs, logs) — keeps source
#   make help          Show this message
# ─────────────────────────────────────────────────────────────────────────────

COMPOSE      = docker compose
COMPOSE_PROD = docker compose -f docker-compose.yml -f docker-compose.prod.yml

.PHONY: up up-prod down logs build build-prod restart status \
        migrate import-json \
        clean clean-runtime test help

# ── Docker Compose (JSON / base mode) ────────────────────────────────────────

up:
	$(COMPOSE) up -d
	@echo ""
	@echo "  ✅ FDAM ML Studio started (JSON backend)"
	@echo ""
	@echo "  Backend:  http://localhost:8000"
	@echo "  Swagger:  http://localhost:8000/docs"
	@echo "  Frontend: http://localhost:5173"
	@echo "  Postgres: localhost:5433 (fdam / fdam_dev_password)"
	@echo ""
	@echo "  Use 'make logs' to follow service logs."
	@echo "  Use 'make up-prod' for PostgreSQL + nginx single-port mode."

down:
	$(COMPOSE_PROD) down 2>/dev/null; $(COMPOSE) down

logs:
	$(COMPOSE) logs -f

build:
	$(COMPOSE) build

restart:
	$(COMPOSE) restart

status:
	$(COMPOSE) ps

# ── Docker Compose (PostgreSQL + nginx / production mode) ────────────────────

up-prod:
	$(COMPOSE_PROD) up -d --build
	@echo ""
	@echo "  ✅ FDAM ML Studio started (PostgreSQL + nginx)"
	@echo ""
	@echo "  Entry point: http://localhost       (nginx)"
	@echo "  API (proxy): http://localhost/api/  (via nginx → fdam-ml-api)"
	@echo "  Swagger:     http://localhost/docs"
	@echo "  Health:      http://localhost/health"
	@echo ""
	@echo "  First time? Run: make migrate"
	@echo "  Existing JSON data? Run: make import-json"

build-prod:
	$(COMPOSE_PROD) build

# ── Database operations ───────────────────────────────────────────────────────

migrate:
	@echo "Running Alembic migrations inside fdam-ml-api..."
	$(COMPOSE_PROD) exec fdam-ml-api \
	    python -m alembic upgrade head
	@echo "✅ Migration complete."

import-json:
	@echo "Migrating JSON metadata → PostgreSQL..."
	$(COMPOSE_PROD) exec fdam-ml-api \
	    python scripts/migrate_json_to_postgres.py --verify
	@echo "✅ JSON import complete."

# ── Cleanup ───────────────────────────────────────────────────────────────────

clean:
	$(COMPOSE_PROD) down -v 2>/dev/null; $(COMPOSE) down -v
	docker system prune -f
	@echo "✅ Containers, named volumes, and dangling images removed."

clean-runtime:
	@echo "Removing runtime artifacts (outputs/, logs/content)..."
	find outputs -type f ! -name .gitkeep -delete 2>/dev/null || true
	find logs    -type f ! -name .gitkeep -delete 2>/dev/null || true
	@echo "✅ Runtime artifacts cleared (source files untouched)."

# ── Local development / CI ───────────────────────────────────────────────────

test:
	@echo "=== Backend: pytest ==="
	.venv/bin/python -m pytest -v
	@echo ""
	@echo "=== Backend: ruff ==="
	.venv/bin/python -m ruff check src tests scripts
	@echo ""
	@echo "=== Frontend: build ==="
	cd frontend && npm run build
	@echo ""
	@echo "✅ All checks passed."

# ── Help ─────────────────────────────────────────────────────────────────────

help:
	@echo ""
	@echo "FDAM ML Studio — available make targets:"
	@echo ""
	@echo "  Docker Compose (JSON mode — dev-friendly, direct ports):"
	@echo "    make up              Start all services (JSON backend)"
	@echo "    make down            Stop all services"
	@echo "    make logs            Follow service logs (Ctrl-C to exit)"
	@echo "    make build           Rebuild Docker images (base mode)"
	@echo "    make restart         Restart running containers"
	@echo "    make status          Show container status"
	@echo ""
	@echo "  Docker Compose (PostgreSQL + nginx mode):"
	@echo "    make up-prod         Start with PostgreSQL backend + nginx proxy"
	@echo "    make build-prod      Rebuild images for prod mode"
	@echo "    make migrate         Run Alembic DB migrations (first-time setup)"
	@echo "    make import-json     Import existing JSON data into PostgreSQL"
	@echo ""
	@echo "  Cleanup:"
	@echo "    make clean           Remove containers + volumes + prune images"
	@echo "    make clean-runtime   Clear outputs/ and logs/ (keep source)"
	@echo ""
	@echo "  Local dev / CI:"
	@echo "    make test            pytest + ruff + frontend tsc build"
	@echo ""
	@echo "  URLs — JSON mode (make up):"
	@echo "    Backend API : http://localhost:8000"
	@echo "    Swagger UI  : http://localhost:8000/docs"
	@echo "    Frontend    : http://localhost:5173"
	@echo "    PostgreSQL  : localhost:5433"
	@echo ""
	@echo "  URLs — Production mode (make up-prod):"
	@echo "    Entry point : http://localhost"
	@echo "    API (proxy) : http://localhost/api/"
	@echo "    Swagger UI  : http://localhost/docs"
	@echo "    Health      : http://localhost/health"
	@echo ""
