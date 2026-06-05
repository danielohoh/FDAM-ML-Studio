# ─────────────────────────────────────────────────────────────────────────────
# FDAM ML Studio — Backend (FastAPI) Container Image (Phase 5-B)
#
# Build stages (single stage — ML deps are large, no benefit from multi-stage):
#   1. Install system deps (libgomp1 for LightGBM, libpq-dev for psycopg2, curl)
#   2. Install Python deps from requirements.txt
#   3. Copy application source + scripts
#   4. Create persistent directory stubs (overridden by volume mounts)
# ─────────────────────────────────────────────────────────────────────────────
FROM python:3.11-slim

# ── System dependencies ───────────────────────────────────────────────────────
# libgomp1   : GNU OpenMP runtime required by LightGBM
# libpq-dev  : PostgreSQL client library (required by psycopg2-binary)
# curl       : used by the Docker healthcheck (GET /health)
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libgomp1 \
        libpq-dev \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# ── Python dependencies (separate layer for build-cache efficiency) ───────────
# Copy manifests first — pip install layer is only invalidated when these change.
COPY requirements.txt pyproject.toml README.md ./
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# ── Application source ────────────────────────────────────────────────────────
COPY src/       ./src/
COPY scripts/   ./scripts/   
COPY api.py     ./
COPY train.py   ./
COPY predict.py ./

# ── Sample data (used by tests; runtime data is mounted as a volume) ──────────
COPY data/samples/ ./data/samples/

# ── Persistent directory stubs ────────────────────────────────────────────────
# These are overridden by volume mounts in docker-compose.yml.
# Creating them here ensures the container starts without errors even without mounts.
RUN mkdir -p \
        data/raw \
        data/processed \
        metadata \
        models \
        outputs/reports \
        outputs/predictions \
        logs

# ── Default environment (overridden by docker-compose / .env) ─────────────────
ENV APP_ENV=docker \
    DATA_DIR=/app/data \
    MODEL_DIR=/app/models \
    METADATA_DIR=/app/metadata \
    OUTPUT_DIR=/app/outputs \
    ENABLE_API_AUTH=false \
    FDAM_ML_API_KEY=dev-secret-key \
    CORS_ORIGINS="http://localhost:5173,http://localhost:3000,http://localhost" \
    STORAGE_BACKEND=json

EXPOSE 8000

# ── Healthcheck — calls the unauthenticated /health endpoint ──────────────────
HEALTHCHECK \
    --interval=30s \
    --timeout=10s \
    --start-period=40s \
    --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# ── Entrypoint ────────────────────────────────────────────────────────────────
CMD ["uvicorn", "src.api.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "1"]
