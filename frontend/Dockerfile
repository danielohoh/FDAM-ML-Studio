# ─────────────────────────────────────────────────────────────────────────────
# FDAM ML Studio — Frontend (React/Vite) Container Image
# Multi-stage: deps → build (VITE_API_BASE_URL baked in) → nginx serve
# Phase 5-A: MVP Docker packaging
# ─────────────────────────────────────────────────────────────────────────────

# ── Stage 1: Install npm dependencies ────────────────────────────────────────
# Separate stage for cache efficiency: reinstall only when package files change.
FROM node:20-alpine AS deps

WORKDIR /app

# Only copy manifests — keeps this layer cached when source changes.
COPY package.json package-lock.json ./
RUN npm ci --frozen-lockfile

# ── Stage 2: Build the Vite bundle ───────────────────────────────────────────
FROM node:20-alpine AS build

WORKDIR /app

# Reuse installed modules from deps stage
COPY --from=deps /app/node_modules ./node_modules

# Copy all frontend source files
COPY package.json package-lock.json ./
COPY tsconfig.json tsconfig.node.json tsconfig.app.json ./
COPY vite.config.ts ./
COPY index.html ./
COPY src/ ./src/
# public/ is optional — Vite projects may not have it
# COPY public/ ./public/

# ── VITE_API_BASE_URL ─────────────────────────────────────────────────────────
# Vite replaces import.meta.env.VITE_* at BUNDLE TIME via static substitution.
# This value is baked into the JS bundle — it is NOT a runtime env var.
# Change this URL → must rebuild the image (docker compose build frontend).
#
# For local Docker Compose: browser reaches backend at localhost:8000 (host port).
# For remote deployment:    pass --build-arg VITE_API_BASE_URL=https://api.example.com
ARG  VITE_API_BASE_URL=http://localhost:8000
ENV  VITE_API_BASE_URL=${VITE_API_BASE_URL}

RUN npm run build
# Output: /app/dist/

# ── Stage 3: Serve with nginx ─────────────────────────────────────────────────
# Final image contains ONLY the compiled static assets + nginx.
# No Node.js, no source code, no node_modules.
FROM nginx:1.27-alpine AS production

# Replace default nginx site with our SPA config
RUN rm /etc/nginx/conf.d/default.conf
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Copy compiled assets from build stage
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

# nginx:alpine includes wget; use it for healthcheck
HEALTHCHECK \
    --interval=30s \
    --timeout=10s \
    --start-period=10s \
    --retries=3 \
    CMD wget --quiet --tries=1 --spider http://localhost/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
