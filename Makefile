# ─────────────────────────────────────────────────────────────────────────────
# FDAM ML Studio — Makefile
# Convenience shortcuts for Docker Compose + local development tasks.
#
# Usage:
#   make up       Start all services (background)
#   make down     Stop all services
#   make logs     Follow live logs
#   make build    Rebuild Docker images
#   make test     Run pytest + ruff + frontend build (requires local deps)
#   make status   Show service status
#   make clean    Stop and remove containers + volumes
#   make help     Show this message
# ─────────────────────────────────────────────────────────────────────────────

COMPOSE = docker compose

.PHONY: up down logs build restart status clean test help

# ── Docker Compose ────────────────────────────────────────────────────────────

up:
	$(COMPOSE) up -d
	@echo ""
	@echo "  Backend:  http://localhost:8000"
	@echo "  Swagger:  http://localhost:8000/docs"
	@echo "  Frontend: http://localhost:5173"
	@echo ""
	@echo "Use 'make logs' to follow service logs."

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f

build:
	$(COMPOSE) build

restart:
	$(COMPOSE) restart

status:
	$(COMPOSE) ps

clean:
	$(COMPOSE) down -v
	docker system prune -f
	@echo "Containers and dangling images removed."

# ── Local development / CI ───────────────────────────────────────────────────

test:
	@echo "=== Backend: pytest ==="
	pytest -v
	@echo ""
	@echo "=== Backend: ruff ==="
	ruff check src tests
	@echo ""
	@echo "=== Frontend: build ==="
	cd frontend && npm run build
	@echo ""
	@echo "All checks passed."

# ── Help ─────────────────────────────────────────────────────────────────────

help:
	@echo ""
	@echo "FDAM ML Studio — available make targets:"
	@echo ""
	@echo "  Docker Compose:"
	@echo "    make up       Start fdam-ml-api + fdam-ml-frontend (detached)"
	@echo "    make down     Stop all services"
	@echo "    make logs     Follow service logs (Ctrl-C to exit)"
	@echo "    make build    Rebuild Docker images"
	@echo "    make restart  Restart running containers"
	@echo "    make status   Show container status"
	@echo "    make clean    Remove containers + volumes + prune images"
	@echo ""
	@echo "  Local dev / CI:"
	@echo "    make test     pytest + ruff + frontend tsc build"
	@echo ""
	@echo "  URLs after 'make up':"
	@echo "    Backend API : http://localhost:8000"
	@echo "    Swagger UI  : http://localhost:8000/docs"
	@echo "    Frontend    : http://localhost:5173"
	@echo ""
